"""Puts the application together: saved state, PoB calculations and game log."""
from __future__ import annotations

import base64
import binascii
import copy
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from importlib.metadata import version
from pathlib import Path
from threading import Lock
from typing import Any

from ..builds.build_file import BuildFile
from ..builds.importer import SLOT_MAP, estimate_level, load_into_engine, slot_of
from ..builds.share_code import decode_pob_code
from ..league import League, active_league
from ..paths import FROZEN
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from ..sheet import extract, icons, trade
from ..sheet.art import GameArt
from ..sheet.assets import add_pictures, gem_cards, write_art, write_assets
from . import character as char
from . import game_log, lootfilter, release, screenshot, skill_panel, vendor
from .advisor import Advisor
from .campaign import Campaign
from .diskcache import DiskCache
from .store import Store
from .worker import Worker
from .workshop import Workshop

ROUTE_POINTS = 12, 40  # shortest and longest suggested route
ROUTE_AHEAD = 10  # points shown after the ones to spend now
MEMORY = 40  # results kept in memory
QUALITY = 30  # 20% with currency; corruption and some uniques go further
PLAY = ("packs", "rares", "bosses", "danger")  # kinds of fight of "How to play", in the order shown
SCENE_TAIL = 400_000  # bytes read again at the end of the log to find the current zone


def _in_engine(f):
    """PoB has a single global state: everything that touches it goes through the same thread."""
    @wraps(f)
    def run(self, *args, **kwargs):
        return self._ask(f, self, *args, **kwargs)
    return run


def _then_free(f, *args, **kwargs):
    try:
        return f(*args, **kwargs)
    finally:
        # the game's textures, kept while icons are being written (100 MB): written icons stay on disk
        icons.release()


def _code_date() -> str:
    """Installed, the version says it all. From the sources, the code changes without a new version."""
    if FROZEN:
        return ""
    return str(max(f.stat().st_mtime_ns for f in Path(__file__).parents[1].rglob("*.py")))


def _support_ids(skill: dict) -> list[str]:
    return [x if isinstance(x, str) else x["id"] for x in skill.get("support_skills", [])]


class App:
    def __init__(self, assets: Path, store: Store | None = None, league: League | None = None, log: Path | None = None):
        self.league, self.store, self.assets = league or active_league(), store or Store(), assets
        self.campaign = Campaign.load(self.league)
        self._default_log, self._log_searched = log, log is not None
        self._thread, self._pictures_lock = Worker(), Lock()
        self._memo: dict[tuple, Any] = {}
        self._memo_lock = Lock()
        data = json.dumps([self.campaign.rewards, self.campaign.acts, self.campaign.drops], sort_keys=True)  # changes with a data update
        self._disk = DiskCache(assets / "results.db", f"{version('exulux')} {self.league.id} {self.league.pob_commit} "
                                                      f"{hashlib.md5(data.encode()).hexdigest()} {_code_date()}")
        self._wordings: screenshot.Wordings | None = None
        self._prints: dict[str, list] = {}  # icons of supports, by file
        self._shared: dict[str, set[str]] = {}  # supports that show the same icon, as tiers I and II do
        self._loaded: tuple[str, list[str]] | None = None
        self._art: dict[str, str | None] = {}
        self.updater = release.Updater(assets.parent / "update")
        before, now = self.store.get("version"), version("exulux")
        self._updated = now if before and before != now else None  # said once, when the page opens
        self.store.set("version", now)
        self._start()

    @_in_engine
    def _start(self) -> None:
        self.engine, self.tree = PobEngine(), TreeIndex(self.league.tree_version)
        self.engine.run("newBuild()")
        self.icons = write_assets(self.assets, self.engine, self.tree)
        self.pictures = GameArt(self.assets / "items")
        self.advisor, self.workshop = Advisor(self.engine), Workshop(self.engine)
        gems = self.advisor.gems()
        # Several gems can have one name: the gem the player finds, not the one a unique triggers, and else always the same one
        self.gem_ids: dict[tuple[str, bool], str] = {}
        for g in sorted(gems, key=lambda g: (g.get("triggered", False), g["id"])):
            self.gem_ids.setdefault((g["name"], g["support"]), g["id"])
        self.gem_names = {g["id"]: g["name"] for g in gems}
        self.gem_bank = {("support" if g["support"] else "skill", g["name"]): g for g in reversed(self.workshop.gems())}
        self.support_ids = {name: i for i, name in self.gem_names.items() if ("support", name) in self.gem_bank}
        for (kind, _), g in self.gem_bank.items():
            if kind == "support" and g.get("tier"):
                g["from"] = self.campaign.found_from("supportTier", g["tier"])
        self.item_bank = self.workshop.items()
        self.areas: dict[tuple[int, str], dict] = {}
        for a in self.workshop.areas():  # a zone can be in several parts: the one with its boss counts
            if not self.areas.get((a["act"], a["name"]), {}).get("bosses"):
                self.areas[a["act"], a["name"]] = a
        self.links, self.starts = self.advisor.links()
        self.sid = {v: k for k, v in self.tree.by_string_id.items()}

    def _ask(self, f, *args, page: bool = False, **kwargs) -> Any:
        """Runs `f` in PoB's thread, after what it is already doing. From that thread, runs it at once: waiting for itself would never end."""
        if self._thread.inside():
            return f(*args, **kwargs)
        return self._thread.submit(_then_free, f, *args, page=page, **kwargs).result()

    def close(self) -> None:
        self._thread.shutdown()
        self._disk.close()

    # --- target build -----------------------------------------------------
    def _target(self, state: dict) -> dict | None:
        aim = (state.get("guide") or {}).get("plan")
        try:
            plan = self.store.state(aim) if aim else None
        except LookupError:  # build deleted since then
            plan = None
        return plan and {"plan": aim, "name": plan["name"], "level": plan["level"], "key": self._key(plan),
                         "ascendancy": self.tree.ascendancies.get(plan["build"]["ascendancy"], (None, None))[1]}

    # --- loading into PoB ------------------------------------------------
    def _key(self, state: dict) -> str:
        """What PoB computes from: how to play is only text, and changing it computes nothing again."""
        return hashlib.md5(json.dumps({k: v for k, v in state.items() if k != "play"}, sort_keys=True).encode()).hexdigest()

    def _load(self, state: dict) -> list[str]:
        key = self._key(state)
        if not self._loaded or self._loaded[0] != key:
            self._loaded = None
            self._loaded = (key, load_into_engine(self.engine, char.to_build(state, self.campaign), self.tree))
        return self._loaded[1]

    def _remember(self, state: dict, what: str, compute) -> Any:
        """A result already known comes back at once, even while PoB calculates something else."""
        value = self._known(self._result_key(state, what))
        return copy.deepcopy(self._ask(self._compute, state, what, compute, page=True) if value is None else value)

    def _result_key(self, state: dict, what: str) -> tuple:
        target = self._target(state)  # advice also changes when the target build changes
        return self._key(state), what, target and target["key"]

    def _known(self, key: tuple) -> Any:
        with self._memo_lock:
            value = self._memo.get(key)
        if value is None and (value := self._disk.get(key)) is not None:
            self._keep(key, value)
        return value

    def _keep(self, key: tuple, value: Any) -> None:
        with self._memo_lock:
            while len(self._memo) >= MEMORY:
                self._memo.pop(next(iter(self._memo)))
            self._memo[key] = value

    def _compute(self, state: dict, what: str, compute) -> Any:
        key = self._result_key(state, what)  # the target build may have changed, or the result been found, while waiting for PoB
        value = self._known(key)
        if value is None:
            value = compute()
            self._disk.put(key, value)
            self._keep(key, value)
        return value

    # --- reading ----------------------------------------------------------
    def _picture(self, ascendancy: str | None, class_name: str) -> str | None:
        look = ascendancy or class_name
        if look not in self._art:
            self._art[look] = self._ask(write_art, ascendancy or "", class_name, self.assets, self.icons)
        return self._art[look]

    def _summary(self, id: int) -> dict:
        s = self.store.state(id)
        target = self._target(s)
        ascendancy = self.tree.ascendancies.get(s["build"]["ascendancy"], (None, None))[1]
        return {"id": id, "name": s["name"], "plan": bool(s.get("plan")), "level": s["level"], "class": s["class"], "ascendancy": ascendancy,
                "art": self._picture(ascendancy, s["class"]), "aim": target and target["name"],
                "last": self.store.history(id, 1)[0]["at"]}

    def overview(self) -> dict:
        characters = [self._summary(c["id"]) for c in self.store.characters(self.league.id)]
        current = self.store.get("current")
        if current not in [c["id"] for c in characters]:
            current = characters[0]["id"] if characters else None
        return {"league": {"name": self.league.name, "gameVersion": self.league.game_version, "pobDate": self.league.pob_date,
                           "late": self.league.pob_may_be_late},
                "characters": characters, "current": current,
                "classes": sorted({c for c, _ in self.tree.ascendancies.values()}),
                "conditions": char.CONDITIONS, "enemies": char.ENEMIES, "version": version("exulux"),
                "drops": {k: v for k, v in self.campaign.drops.items() if k in ("supportSockets", "supportTier", "jewels")},
                "acts": [{k: a[k] for k in ("act", "levels", "focus")} for a in self.campaign.acts]}

    def character(self, id: int) -> dict:
        """Everything the character sheet shows."""
        state = self.store.state(id)

        def compute() -> dict:
            data = extract.loaded(self.engine, char.to_build(state, self.campaign), self._load(state))
            add_pictures(data, self.icons, self.pictures)
            names = {g["name"] for s in data["skills"] for g in s}
            return {"stage": data | {"label": state["name"], "text": "", "file": "character.build"},
                    "gems": gem_cards(self.engine, names, self.icons, self.pictures),
                    "art": write_art(data["ascendancy"] or "", data["class"], self.assets, self.icons)}
        return self._remember(state, "character", compute) | {
            "id": id, "plan": bool(state.get("plan")), "name": state["name"], "level": state["level"], "penalty": state["penalty"], "focus": state["focus"],
            "conditions": state["conditions"], "enemy": state.get("enemy", char.ENEMY), "points": char.points(state, self.campaign),
            "quests": state["quests"], "rewards": self.campaign.rewards, "skills": self._skill_names(state),
            "attributes": self._attributes(state), "follow": state.get("guide"), "target": self._target(state),
            "ascendancy": state["build"]["ascendancy"],
            "ascendancies": sorted(([i, a, self._picture(a, c)] for i, (c, a) in self.tree.ascendancies.items() if c == state["class"]), key=lambda x: x[1]),
            "history": self.store.history(id)}

    def _attributes(self, state: dict) -> dict[int, str]:
        """Attribute chosen on each attribute passive."""
        return {self.tree.by_string_id[p["id"]]: p["additional_text"].removeprefix("Allocate ") for p in state["build"]["passives"]
                if p["id"] in self.tree.by_string_id and (p.get("additional_text") or "").startswith("Allocate ")}

    def _gem(self, id: str) -> str:
        return self.gem_names.get(id, id.rsplit("/", 1)[-1])

    def _skill_names(self, state: dict) -> list[dict]:
        out = []
        for s in state["build"]["skills"]:
            level = re.match(r"Level (\d+)", s.get("additional_text") or "")
            out.append({"name": self._gem(s["id"]), "level": int(level[1]) if level else None,
                        "supports": [self._gem(x) for x in _support_ids(s)]} | ({"part": s["part"]} if s.get("part") else {}))
        return out

    def advice(self, id: int) -> dict:
        """Passives and gems: what to take now."""
        state = self.store.state(id)
        target = self._target(state)
        gems = self._remember(state, "gems", lambda: self._gem_advice(
            state, char.to_build(self.store.state(target["plan"]), self.campaign))) if target else []
        return self._remember(state, "route", lambda: self._route(state)) | {"gems": gems}

    def route(self, id: int) -> dict:
        """Passives only, in the order to take them."""
        state = self.store.state(id)
        return self._remember(state, "route", lambda: self._route(state))

    def _named(self, sid: str) -> dict:
        id = self.tree.by_string_id[sid]
        return {"id": id, "sid": sid, "name": self.tree.nodes[str(id)]["name"]}

    def _route(self, state: dict) -> dict:
        weight, target = char.FOCUS[state["focus"]], self._target(state)
        length = min(max(char.points(state, self.campaign)["free"] + ROUTE_AHEAD, ROUTE_POINTS[0]), ROUTE_POINTS[1])
        out = {"target": target, "route": [], "extra": [], "ascendancy": [], "progress": None, "attribute": self._attribute(state)}
        taken = {p["id"] for p in state["build"]["passives"] if p["id"] in self.tree.by_string_id}
        wanted: set[int] = set()
        if target and not state["build"]["ascendancy"]:  # not chosen yet: the one of the target build
            state = copy.deepcopy(state)
            state["build"]["ascendancy"] = self.store.state(target["plan"])["build"]["ascendancy"]
        self._load(state)
        if target:
            build = char.to_build(self.store.state(target["plan"]), self.campaign)
            ids = {i for i in build.passives if i in self.tree.by_string_id}
            main = {i for i in ids if not i.startswith("Ascendancy")}
            wanted = {self.tree.by_string_id[i] for i in main}
            out["progress"] = {"have": len(main & taken), "all": len(main)}
            out["extra"] = [self._named(i) for i in sorted(taken - main) if not i.startswith("Ascendancy")]
            if main - taken:
                out["route"] = self.advisor.route(wanted, length, weight)
            if trials := {self.tree.by_string_id[i] for i in ids - main - taken}:
                out["ascendancy"] = self.advisor.route(trials, len(trials), weight)
        else:
            out["route"] = self.advisor.route(set(), length, weight)
            out["ascendancy"] = self._next_trial(state, weight)
        out["nearby"] = self.advisor.nearby(wanted, weight)
        for step in out["route"] + out["nearby"] + out["ascendancy"]:
            step["icon"] = self.icons.get(step.get("icon"))
        return out

    def _next_trial(self, state: dict, weight: float) -> list[dict]:
        """Without a build to aim for: the ascendancy passives worth the most, in order, up to the 8 points of the trials."""
        chosen = state["build"]["ascendancy"]
        have = {p["id"] for p in state["build"]["passives"]}
        free = {n for n, sid in self.sid.items() if sid.startswith(f"Ascendancy{chosen}") and sid not in have}
        left = 8 - len([i for i in have if i.startswith("Ascendancy")])
        if not chosen or left < 1 or not free:
            return []
        steps = self.advisor.route(free, left, weight, strict=True)
        while steps and steps[-1]["dps"] < .001 and steps[-1]["ehp"] < .001:
            steps.pop()  # worth nothing that PoB can measure
        return steps

    def _own_dps(self, state: dict, index: int) -> float:
        """DPS of the character's skill number `index`, on its own."""
        self._loaded = None
        load_into_engine(self.engine, char.to_build(state, self.campaign), self.tree)
        self.engine.run(f"build.mainSocketGroup = {index + 1}")
        self.engine.recalc()
        return self.engine.stats(["CombinedDPS"]).get("CombinedDPS", 0)

    def _gem_advice(self, state: dict, target: BuildFile) -> list[dict]:
        """Gem differences with the target build, and what they change for the skill concerned."""
        have = {s["id"]: i for i, s in enumerate(state["build"]["skills"])}
        out, level = [], state["level"]
        # What can be found at this level: the main skill has the best support sockets, the others follow an act later
        last_act = max((a["levels"][1] for a in self.campaign.acts if a["levels"][1] < level), default=1)
        # A skill can have one entry per act, with other supports: only the one in use counts, or else the first to come
        soonest: dict[str, dict] = {}
        for s in sorted(target.skills, key=lambda s: s.get("level_interval", [1, 100])[0]):
            if level <= s.get("level_interval", [1, 100])[1]:
                soonest.setdefault(s["id"], s)
        lasting = {s["id"] for s in target.skills if s.get("level_interval", [1, 100])[1] >= 100}
        current = sorted((s for s in target.skills if soonest.get(s["id"]) is s), key=lambda s: s["id"] in lasting)
        main = next((s for s in current if self._used_from(s) <= level), None)
        for skill in current:
            best = self.campaign.allows("supportSockets", level if skill is main or level > 65 else last_act)
            index, wanted = have.get(skill["id"]), self._fit(skill, level, best)
            owned = _support_ids(state["build"]["skills"][index]) if index is not None else []
            add = [x for x in wanted if x not in owned]
            if index is not None and not add:
                continue
            change = None
            if index is not None and (dps := self._own_dps(state, index)):
                after = copy.deepcopy(state)
                after["build"]["skills"][index]["support_skills"] = wanted
                change = self._own_dps(after, index) / dps - 1
            out.append({"skill": self._gem(skill["id"]), "new": index is None, "add": [self._gem(x) for x in add],
                        "remove": [self._gem(x) for x in owned if x not in wanted], "from": self._used_from(skill),
                        "dps": change, "supports": [self._gem(x) for x in wanted]})
        names = {n for e in out for n in (e["skill"], *e["add"], *e["remove"])}
        cards = gem_cards(self.engine, names, self.icons, self.pictures)
        return [e | {"cards": {n: cards[n] for n in (e["skill"], *e["add"], *e["remove"]) if n in cards}} for e in out]

    def road(self, id: int) -> dict:
        """The campaign act by act: where to go, what to take, and what the build needs at each act."""
        state = self.store.state(id)
        plan = self._plan(state)
        acts = [a | {"steps": [s | {k: v for k in ("level", "bosses") if (v := self.areas.get((a["act"], s["area"]), {}).get(k))}
                               for s in a["steps"]]} for a in self.campaign.acts]
        if plan and acts:
            for act, needs in zip(acts, self._remember(plan, "road", lambda: self._needs(plan))):
                act["build"] = needs
        return {"acts": acts, "done": self.store.get(f"road:{id}", []), "name": plan and plan["name"], "own": bool(state.get("plan"))}

    def _plan(self, state: dict) -> dict | None:
        """The build to follow: itself for a planned build, or the target of a character."""
        return state if state.get("plan") else self.store.state(t["plan"]) if (t := self._target(state)) else None

    def loot_filter(self, id: int, base: str | None) -> dict:
        """Saves a loot filter that highlights the gear to aim for, act by act, in front of the chosen filter."""
        if not self._plan(self.store.state(id)):
            raise ValueError("Choose a build to follow first, on the Builds page.")
        stages, low = [], 1
        for a in self.campaign.acts:
            g = self.goal(id, a["act"])
            stages.append(self._looked_for(g, f"act {a['act']}", a["levels"][0], a["levels"][1]))
            low = a["levels"][1] + 1
        g = self.goal(id, 0)
        stages.append(self._looked_for(g, "after the campaign", low, None))
        path = lootfilter.write(g["name"], stages, base or None)
        return {"path": str(path), "count": sum(len(s["bases"]) + len(s["runes"]) for s in stages)}

    def vendor_search(self, id: int) -> dict:
        """Text to paste in the search box of a vendor or the stash: it lights up the items with a modifier the build wants."""
        state = self.store.state(id)
        if not self._plan(state):
            raise ValueError("Choose a build to follow first, on the Builds page.")
        # the gear of the act the character is in: what helps at level 10 is not what the finished build wants
        act = 0 if state.get("plan") else next((a["act"] for a in self.campaign.acts if state["level"] <= a["levels"][1]), 0)
        items = [i for i in self.goal(id, act)["stage"]["items"] if i.get("rarity") != "UNIQUE" and i.get("class") not in ("Flask", "Charm")]
        return {"act": act, "searches": vendor.searches(items, self._item_classes(), self._mod_lines())}

    @_in_engine
    def _item_classes(self) -> list[str]:
        return json.loads(self.engine.run('''local json = require "dkjson"; local out, seen = {}, {}
          for _, b in pairs(data.itemBases) do if b.type and not seen[b.type] then seen[b.type] = true; out[#out + 1] = b.type end end
          return json.encode(out)'''))

    def _quality_gain(self) -> dict | None:
        """What 20% quality on the main skill brings, measured by PoB on the build just loaded."""
        put = self.engine.run('''return function(q)
          local g = build.skillsTab.socketGroupList[build.mainSocketGroup]
          for _, gem in ipairs(g and g.gemList or {}) do
            if gem.gemData and not gem.gemData.grantedEffect.support then
              local old = gem.quality or 0
              gem.quality = q
              build.skillsTab:ProcessSocketGroup(g)
              return gem.gemData.name, old
            end
          end
        end''')
        before = self.engine.stats(["CombinedDPS"]).get("CombinedDPS") or 0
        found = put(20)
        if not found or not before:
            return None
        name, old = found
        self.engine.recalc()
        after = self.engine.stats(["CombinedDPS"]).get("CombinedDPS") or 0
        put(old)
        self.engine.recalc()
        return {"skill": name, "from": old, "gain": after / before - 1} if old < 20 else None

    @staticmethod
    def _looked_for(g: dict, label: str, low: int, high: int | None) -> dict:
        items = g["stage"]["items"]
        runes = [r for i in items for r in (i.get("sockets") or {}).get("runes", []) if r != "None"]
        return {"label": label, "from": low, "to": high, "runes": runes,
                # flasks drop all the time: the filter would ring for each of them
                "bases": [i["base"] for i in items if i.get("base") and not i["slot"].startswith("Flask")]}

    def goal(self, id: int, act: int = 0) -> dict | None:
        """What the build should look like at the end of an act, or when complete (0): gear, gems, passives and numbers."""
        plan = self._plan(self.store.state(id))
        if not plan:
            return None
        if act and act not in {a["act"] for a in self.campaign.acts}:
            raise ValueError("This act does not exist.")

        def compute() -> dict:
            state = self._at_act(plan, act) if act else copy.deepcopy(plan)
            if not act:
                state["build"]["skills"] = [s for s in state["build"]["skills"] if self._in_use(s, state["level"])]
            reach, before = self.campaign.reach(act), self.campaign.reach(act - 1)
            limits = {"sockets": self.campaign.allows("supportSockets", reach), "others": self.campaign.allows("supportSockets", before),
                      "tier": self.campaign.allows("supportTier", reach)} if act and self.campaign.drops else None
            data = extract.loaded(self.engine, char.to_build(state, self.campaign), self._load(state))
            own = self.engine.stats(["Str", "ReqStr", "Dex", "ReqDex", "Int", "ReqInt"])
            quality = self._quality_gain()
            found = trade.links(self.engine, self.league.name)
            for i in data["items"]:
                i["trade"] = found.get(i["slot"])
            needs = {k: [own.get(k) or 0, own.get(f"Req{k}") or 0] for k in ("Str", "Dex", "Int")}
            add_pictures(data, self.icons, self.pictures)
            names = {g["name"] for s in data["skills"] for g in s}
            gem_level = max((g["level"] or 0 for s in data["skills"] for g in s[:1]), default=0)
            return {"needs": needs, "name": plan["name"], "act": act, "level": state["level"], "penalty": state["penalty"], "stage": data,
                    "quality": quality, "gemLevel": {"level": gem_level, "from": self.campaign.found_from("skillTier", gem_level)
                                 if any(v >= gem_level for _, v in self.campaign.drops.get("skillTier", [])) else None} if gem_level else None,
                    "skills": [n | {"from": self._used_from(s), "key": "Persistent" not in (self.gem_bank.get(("skill", n["name"]), {}).get("tags") or "")}
                               for s, n in zip(state["build"]["skills"], self._skill_names(state))],
                    "limits": limits, "keys": self.campaign.allows("skillBar", 1) if self.campaign.drops.get("skillBar") else None,
                    "gems": gem_cards(self.engine, names, self.icons, self.pictures)}
        return self._remember(plan, f"goal {act}", compute) | {
            "play": {k: plan.get("play", {}).get(k, "") for k in PLAY}, "named": [s["name"] for s in self._skill_names(plan)]}

    def _slots(self, state: dict) -> list[dict]:
        return [{"slot": s, "entry": e} for e in state["build"]["inventory_slots"] if (s := slot_of(e, self.tree)) and self._is_slot(s)]

    def _at_act(self, plan: dict, act: int) -> dict:
        """A planned build, cut down to what a character has at the end of an act."""
        acts, needs = self.campaign.acts, self._remember(plan, "road", lambda: self._needs(plan))
        taken = {self.sid[i] for a, n in zip(acts, needs) if a["act"] <= act for p in n["passives"] + n["ascendancy"] for i in p["path"]}
        return self._cut(plan, act, taken)

    def _cut(self, plan: dict, act: int, taken: set[str], gear: dict[str, str] | None = None) -> dict:
        """A planned build at the end of an act, with these passives: level, rewards, skills and gear of then."""
        past = [a for a in self.campaign.acts if a["act"] <= act] or self.campaign.acts[:1]
        level = min(past[-1]["levels"][1], plan["level"])
        state = copy.deepcopy(plan) | {"level": level, "penalty": max(past[-1].get("penalty", 0), plan["penalty"])}
        state["quests"] = {r: v for r, v in plan["quests"].items() if self.campaign.by_id.get(r, {}).get("act", 0) <= act}
        build = state["build"]
        build["passives"] = [p for p in build["passives"] if p["id"] in taken]
        build["skills"] = [s | {"additional_text": None} for s in self._skills_at(plan, act)]  # the level of a gem follows the character's
        reach = self.campaign.reach(act)
        state["gemCap"] = self.campaign.allows("skillTier", reach)
        gear, items = self._gear_at(plan, act) if gear is None else gear, []
        for i in self._slots(plan):
            if char.is_jewel(i["slot"]) and i["entry"]["node"] not in taken:
                continue
            if char.is_jewel(i["slot"]) and not self.campaign.allows("jewels", reach):
                continue
            if i["slot"].startswith("Charm ") and int(i["slot"][6:]) > self.campaign.allows("charmSlots", reach):
                continue
            if raw := gear.get(i["slot"]):
                items.append({k: v for k, v in i["entry"].items() if k in ("inventory_id", "slot_x", "node")} | {"raw": raw})
        build["inventory_slots"] = items
        return state

    def _gear_at(self, plan: dict, act: int) -> dict[str, str]:
        """Each item of a planned build as a character can find it by the end of an act."""
        past = [a for a in self.campaign.acts if a["act"] <= act] or self.campaign.acts[:1]
        level, reach = min(past[-1]["levels"][1], plan["level"]), self.campaign.reach(act)
        self._load(plan)
        found = {i["slot"]: self.advisor.earlier(i["slot"], level, self.campaign.allows("itemSockets", reach), self.campaign.allows("runeTier", reach))
                 for i in self._slots(plan)}
        return {slot: raw for slot, raw in found.items() if raw}

    def _used_from(self, entry: dict) -> int:
        """Level from which a skill of a build is used."""
        gem = self.gem_bank.get(("skill", self._gem(entry["id"])), {})
        return max(entry.get("level_interval", [1])[0], gem.get("from") or 1, self.campaign.found_from("skillTier", gem.get("tier") or 1))

    def _fit(self, entry: dict, reach: int, sockets: int) -> list[str]:
        """Supports a skill can have by then: those that drop, or the lesser version of the same one, in the order of the build."""
        tier, out = self.campaign.allows("supportTier", reach), []
        for id in _support_ids(entry):
            gem = self.gem_bank.get(("support", self._gem(id)))
            if gem and gem.get("lineage") and self.campaign.acts and reach < self.campaign.acts[-1]["levels"][1]:
                continue  # they only drop in maps
            if gem and (gem.get("tier") or 0) > tier:
                stem = re.sub(r" [IVX]+$", "", gem["name"])
                lesser = [g for (kind, name), g in self.gem_bank.items()
                          if kind == "support" and 0 < (g.get("tier") or 0) <= tier and re.sub(r" [IVX]+$", "", name) == stem]
                if not lesser:
                    continue
                id = self.support_ids[max(lesser, key=lambda g: g["tier"])["name"]]
            if id not in out:
                out.append(id)
        return out[:sockets]

    def _skills_at(self, plan: dict, act: int) -> list[dict]:
        """Skills of a build at the end of an act. The skills that only help for a time come first: they carry the character until then.
        The main skill gets the rare third or fourth support socket first, and the others an act later."""
        reach, before = self.campaign.reach(act), self.campaign.reach(act - 1)
        top = min(reach + 1, plan["level"])
        used = [s for s in plan["build"]["skills"] if self._used_from(s) <= max(reach, 1) and top <= s.get("level_interval", [1, 100])[1]]
        # A gem kept to the end, with other supports in earlier acts, is not a skill that only helps for a time
        lasting = {s["id"] for s in plan["build"]["skills"] if s.get("level_interval", [1, 100])[1] >= plan["level"]}
        used.sort(key=lambda s: s["id"] in lasting)
        # Persistent skills share the Spirit of the rewards, plus what the gear of the complete build must add for all of them
        cost = lambda s: self.gem_bank.get(("skill", self._gem(s["id"])), {}).get("spirit") or 0
        last = self.campaign.acts[-1]["act"]
        left = self.campaign.spirit(act) + max(0, sum(map(cost, plan["build"]["skills"])) - self.campaign.spirit(last)) if self.campaign.spirit(last) else 10 ** 6
        kept = []
        for s in used:
            if cost(s) <= left or not cost(s):
                left -= cost(s)
                kept.append(s)
        used = kept
        return [s | {"support_skills": self._fit(s, reach, self.campaign.allows("supportSockets", before if n else reach))} for n, s in enumerate(used)]

    def _in_use(self, entry: dict, level: int) -> bool:
        return self._used_from(entry) <= level <= entry.get("level_interval", [1, 100])[1]

    def _needs(self, plan: dict) -> list[dict]:
        """Passives, gems and items of a build, spread over the acts that allow them."""
        ids = [self.tree.by_string_id[p["id"]] for p in plan["build"]["passives"]
               if p["id"] in self.tree.by_string_id and not p["id"].startswith("Ascendancy")]
        points = {a["act"]: a["levels"][1] - 1 + sum(r.get("points", 0) for r in self.campaign.rewards if r["act"] <= a["act"])
                  for a in self.campaign.acts}
        trials = {self.tree.by_string_id[p["id"]] for p in plan["build"]["passives"]
                  if p["id"] in self.tree.by_string_id and p["id"].startswith("Ascendancy")}
        stage = extract.loaded(self.engine, char.to_build(plan, self.campaign), self._load(plan))
        add_pictures(stage, self.icons, self.pictures)
        shown = lambda step: {k: step.get(k) for k in ("id", "name", "type", "stats", "dps", "ehp")} | {
            "icon": self.icons.get(step.get("icon")), "cost": len(step["path"]), "path": [n["id"] for n in step["path"]]}
        # The gear of every act first, while the whole build is in PoB: loading it again for each act takes longer than the rest
        gear = {a["act"]: self._gear_at(plan, a["act"]) for a in self.campaign.acts}
        # Each act takes the passives of the build that help most with the gems and gear of that act
        out, spent, low, climbed, trial, had = [], 0, 0, 0, 0, {}
        left, high, taken = set(ids), set(trials), set()
        for a in self.campaign.acts:
            top, passives, ascendancy = a["levels"][1], [], []
            trial += a.get("trial", 0)
            self._load(self._cut(plan, a["act"], taken, gear[a["act"]]))
            for step in self.advisor.route(left, min(len(left), points[a["act"]] - spent), char.FOCUS[plan["focus"]], strict=True) if left else []:
                spent += len(step["path"])
                passives.append(shown(step))
                taken |= {self.sid[n["id"]] for n in step["path"]}
                left -= {n["id"] for n in step["path"]}
            for step in self.advisor.route(high, trial - climbed, char.FOCUS[plan["focus"]], strict=True) if high and trial > climbed else []:
                climbed += len(step["path"])
                ascendancy.append(shown(step))
                taken |= {self.sid[n["id"]] for n in step["path"]}
                high -= {n["id"] for n in step["path"]}
            gems, now = [], {}
            for entry in self._skills_at(plan, a["act"]):
                name, supports = self._gem(entry["id"]), [self._gem(x) for x in entry["support_skills"]]
                now[name] = supports
                if fresh := [x for x in supports if x not in had.get(name, [])] if name in had else supports or [None]:
                    gems.append({"name": name, "level": self._used_from(entry), "supports": [x for x in fresh if x], "new": name not in had})
            gone, had = sorted(had.keys() - now.keys()), now
            items = [{k: i.get(k) for k in ("slot", "name", "base", "rarity", "art", "level")} for i in stage["items"]
                     if low < max(i.get("level") or 1, 1) <= top]
            out.append({"points": points[a["act"]], "passives": passives, "ascendancy": ascendancy, "gems": sorted(gems, key=lambda g: (not g["new"], g["level"])), "gone": gone,
                        "items": sorted(items, key=lambda i: i["level"] or 0)})
            low = top
        return out

    def step(self, id: int, step: str, done: bool) -> None:
        """Ticks a step of the road. It changes no number, so it is not in the history."""
        if step not in {s["id"] for a in self.campaign.acts for s in a["steps"]}:
            raise ValueError("This step does not exist.")
        self.store.state(id)
        self.store.set(f"road:{id}", sorted(set(self.store.get(f"road:{id}", [])) - {step} | ({step} if done else set())))

    def gear(self, id: int) -> list[dict]:
        state = self.store.state(id)

        def compute():
            self._load(state)
            return self.advisor.gear(char.FOCUS[state["focus"]])
        return self._remember(state, "gear", compute)

    @_in_engine
    def compare(self, id: int, text: str) -> dict:
        return self._compare(self.store.state(id), text)

    def _compare(self, state: dict, text: str) -> dict:
        self._load(state)
        found = self.advisor.compare(text.strip(), char.FOCUS[state["focus"]])
        if not found:
            raise ValueError("Path of Building does not recognise this item. Hover it in game, press Ctrl+C and paste everything here.")
        found["slots"] = [s for s in found["slots"] if self._is_slot(s["slot"])]  # PoB also has slots reserved for some classes
        item = found["item"]
        kind = ("unique", item["name"].split(", ")[0]) if item["rarity"] == "UNIQUE" else ("base", item["base"])
        item["art"] = self.pictures.get(*kind)
        item["tooHigh"] = (item.get("level") or 0) > state["level"]
        return found

    @_in_engine
    def unique(self, name: str) -> dict:
        """Text of a unique known to PoB, with average values."""
        if not (text := self.advisor.unique(name)):
            raise ValueError(f"Path of Building does not have a unique called “{name}”. Copy yours in game instead.")
        return {"text": text}

    # --- workshop: trying gems and items ------------------------------------
    def bank(self) -> dict:
        """Every gem, unique and base, for the pickers."""
        return {"gems": [self.gem_bank[k] for k in sorted(self.gem_bank, key=lambda k: k[1])], **self.item_bank}

    def picture(self, kind: str, name: str) -> Path | None:
        """Picture of a gem or item. It is downloaded the first time someone looks at it."""
        with self._pictures_lock:
            gem = self.gem_bank.get((kind, name))
            if not gem and kind not in ("unique", "base"):
                return None
            if kind == "skill":
                file = self.icons.get(gem.get("icon"))
                return file and self.assets / "icons" / file
        file = self.pictures.get(kind, name)
        if not file and kind == "unique":  # too recent for the source: the picture of its base
            base = next((u["base"] for u in self.item_bank["uniques"] if u["name"] == name), None)
            file = base and self.pictures.get("base", base)
        return file and self.assets / "items" / file

    def _draft(self, state: dict, skills: list[dict]) -> dict:
        """The character with other gems: [{name, level, supports: [name]}]."""
        draft = copy.deepcopy(state)
        draft["build"]["skills"] = self._skill_list(skills, state)
        return draft

    def _measure(self, state: dict, index: int) -> dict | None:
        """Damage, cost and useless supports of skill number `index` of a character."""
        def compute():
            self._load(state)
            self._loaded = None  # the main skill of the engine changes
            return self.workshop.skill(index + 1, state["build"]["skills"][index].get("part"))
        return self._remember(state, f"skill {index}", compute)

    @_in_engine
    def bench(self, id: int, skills: list[dict], index: int) -> dict:
        """What a skill does with these gems, and what it does on the character today."""
        state, draft = self.store.state(id), self._draft(self.store.state(id), skills)
        if type(index) is not int or not 0 <= index < len(skills):
            raise ValueError("Choose a skill first.")
        old = [s["name"] for s in self._skill_names(state)]
        name = skills[index]["name"]
        return {"now": self._measure(draft, index), "before": self._measure(state, old.index(name)) if name in old else None}

    @_in_engine
    def supports(self, id: int, skills: list[dict], index: int, without: str = "") -> list[dict]:
        """Supports that work with a skill, most useful first. `without`: the support whose place is being filled."""
        state = self._draft(self.store.state(id), skills)

        def compute():
            self._load(state)
            self._loaded = None
            return self.workshop.supports(index + 1, without, char.FOCUS[state["focus"]], state["build"]["skills"][index].get("part"))
        if type(index) is not int or not 0 <= index < len(skills):
            raise ValueError("Choose a skill first.")
        return self._remember(state, f"supports {index} {without}", compute)

    @_in_engine
    def uniques(self, id: int, slot: str) -> list[dict]:
        """Uniques that go in a slot, most useful first."""
        state = self.store.state(id)
        if not self._is_slot(slot):
            raise ValueError("This slot does not exist.")

        def compute():
            self._load(state)
            return self.workshop.uniques(slot, char.FOCUS[state["focus"]])
        return self._remember(state, f"uniques {slot}", compute)

    @_in_engine
    def forge(self, id: int, slot: str, base: str, mods: list[str], level: int) -> dict:
        """A rare made of chosen modifiers, compared with the worn item, and what each other modifier would add."""
        if not isinstance(mods, list) or not all(isinstance(m, str) for m in mods) or type(level) is not int or not 1 <= level <= 100:
            raise ValueError("An item level goes from 1 to 100.")
        state = self.store.state(id)
        self._load(state)
        found = self.workshop.forge(slot if self._is_slot(slot) else "", base, mods, level, char.FOCUS[state["focus"]])
        if "error" in found:
            raise ValueError(found["error"])
        return found | {"found": self._compare(state, found["text"])}

    def screenshot(self, picture: str, what: str) -> dict:
        """Reads an item or gem names in a picture (base64). Nothing changes on the character."""
        try:
            data = base64.b64decode(picture, validate=True)
        except (binascii.Error, TypeError):
            raise ValueError("This picture cannot be read.") from None
        names = lambda kind: {n for k, n in self.gem_bank if k == kind}
        if what == "gems" and (rows := skill_panel.read(data, names("skill"))):
            return {"skills": [self._read_skill(row) for row in rows]}
        for invert in screenshot.TRIES:
            lines = screenshot.read_text(data, invert)
            if what == "gems":
                if found := screenshot.read_gems(lines, names("skill"), names("support")):
                    return {"skills": [s | {"level": None, "boosted": False, "cut": False, "supports": [
                        {"seen": None, "options": [n], "sure": True} for n in s["supports"]]} for s in found]}
                continue
            if not self._wordings:
                self._wordings = screenshot.Wordings(self._mod_lines())
            if found := screenshot.read_item(lines, self.item_bank["uniques"], [b["name"] for b in self.item_bank["bases"]], self._wordings):
                return found
        raise ValueError("No skill name was found in this picture. The game must be in English, with the names visible." if what == "gems"
                         else "No item was found in this picture. The game must be in English. Try again with only the item box in the picture.")

    def _read_skill(self, row: dict) -> dict:
        """A skill of the game's panel, with the most likely names for each support icon. `others`: the rest of the supports it takes."""
        icons, supports, fitting = row.pop("icons"), [], self._fitting(row["name"])
        mine = self._icons(fitting) if icons else {}
        names = lambda file: sorted(self._shared[file] & set(fitting) or self._shared[file])
        for icon in icons:
            ranked = skill_panel.rank(icon, mine)[:6]
            if not ranked or ranked[0][0] < skill_panel.LIKELY + .05:  # Path of Building may be wrong about what works with this skill
                best = ranked[0][0] if ranked else 0
                stranger = skill_panel.rank(icon, self._icons([n for k, n in self.gem_bank if k == "support"]))[0]
                if stranger[0] > max(skill_panel.LIKELY, best + skill_panel.CLEAR):
                    ranked = [stranger, *ranked[:5]]
            first, second = ranked[0], ranked[1] if len(ranked) > 1 else (0, "")
            sure = first[0] > skill_panel.LIKELY and first[0] - second[0] > skill_panel.CLEAR and len(names(first[1])) == 1
            supports.append({"seen": skill_panel.as_text(icon), "options": [n for _, f in ranked for n in names(f)], "sure": sure})
        return row | {"supports": supports, "others": fitting if icons else []}

    def _icons(self, names: list[str]) -> dict[str, list]:
        """Icons of these supports, ready to compare, by file. Downloaded the first time."""
        with ThreadPoolExecutor(4) as pool:
            files = dict(zip(names, pool.map(lambda n: self.pictures.get("icon", n), names)))
        taught, out = self.store.get("taught-icons", {}), {}
        for name, file in files.items():
            if not file:
                continue
            if file not in self._prints:
                self._prints[file] = skill_panel.prints_of(Path(file))
            self._shared.setdefault(file, set()).add(name)
            out.setdefault(file, list(self._prints[file])).extend(taught.get(name, []))
        return out

    @_in_engine
    def _fitting(self, skill: str) -> list[str]:
        """Supports that work with a skill on its own."""
        state = char.new("Reading", "Witch")
        state["build"]["skills"] = self._skill_list([{"name": skill}])

        def compute():
            self._load(state)
            self._loaded = None
            return self.workshop.fitting(1)
        return self._remember(state, "fitting", compute)

    def teach(self, icons: list[dict]) -> None:
        """Remembers which support the player saw in a socket: [{"seen": picture, "name": support}]."""
        taught = self.store.get("taught-icons", {})
        for icon in icons:
            if ("support", icon["name"]) not in self.gem_bank:
                raise ValueError("Path of Building does not know this support.")
            seen = screenshot.open_picture(base64.b64decode(icon["seen"])).convert("RGB")
            taught[icon["name"]] = (taught.get(icon["name"], []) + [skill_panel.taught(seen)])[-3:]
        self.store.set("taught-icons", taught)

    @_in_engine
    def _mod_lines(self) -> list[str]:
        return self.workshop.lines()

    # --- changes ----------------------------------------------------------
    def _change(self, id: int, what: str, edit) -> None:
        """Applies `edit`, checks that PoB can load the result, then saves it."""
        state = self.store.state(id)
        before = self._key(state)
        edit(state)
        if self._key(state) != before:
            self._load(state)
            self.store.save(id, state, what)

    def _attribute(self, state: dict) -> str:
        """Attribute most needed by gear and gems."""
        self._load(state)
        s = self.engine.stats(["ReqStr", "ReqDex", "ReqInt"])
        most = max(("ReqInt", "ReqStr", "ReqDex"), key=lambda k: s.get(k, 0))
        return {"ReqStr": "Strength", "ReqDex": "Dexterity", "ReqInt": "Intelligence"}[most]

    @staticmethod
    def _name(name) -> str:
        name = re.sub(r"\s+", " ", str(name or "")).strip()
        if not 1 <= len(name) <= 40:
            raise ValueError("Give the character a name of 1 to 40 characters.")
        return name

    @_in_engine
    def create(self, name: str, class_name: str = "", text: str | None = None, copy_of: int | None = None,
               plan: bool = False, guide: dict | None = None) -> int:
        """New character or planned build: from a class, an imported build (PoB code or .build file), or a copy."""
        name = self._name(name)
        if copy_of:
            state = self.store.state(copy_of) | {"name": name, "guide": None}
            state["build"]["name"] = name
        else:
            found = self._parse(text) if text else {"class": None}
            chosen = found["class"] or class_name
            if chosen not in self.tree.class_int_id:
                raise ValueError("Choose a class.")
            state = char.new(name, chosen)
            if text:
                self._fill(state, found)
                if not found["level"]:
                    self._loaded = None
                    state["level"] = estimate_level(self.engine, char.to_build(state, self.campaign), self.tree)
        if plan and not copy_of:  # a planned build assumes the campaign is finished; its choices remain to be made
            state["quests"] = {r["id"]: True for r in self.campaign.rewards if "options" not in r}
        state["plan"] = bool(plan)
        state["guide"] = self._follow(guide)
        self._load(state)
        id = self.store.create(self.league.id, state, "Created")
        self.store.set("current", id)
        if log := self._log():
            self.store.set(f"log:{id}", log.stat().st_size)
        return id

    def _follow(self, v: dict | None, id: int | None = None) -> dict | None:
        """Checks the build to aim for."""
        if v is None:
            return None
        if isinstance(v, dict) and type(v.get("plan")) is int:
            if v["plan"] == id:
                raise ValueError("A build cannot aim for itself.")
            self.store.state(v["plan"])
            return {"plan": v["plan"]}
        raise ValueError("This build does not exist.")

    def select(self, id: int) -> None:
        self.store.state(id)
        self.store.set("current", id)

    def delete(self, id: int) -> None:
        self.store.delete(id)

    @_in_engine
    def play(self, id: int, play: dict) -> None:
        """How to use the skills of a planned build: one text for each kind of fight, a step on each line."""
        state = self.store.state(id)
        if not state.get("plan"):
            raise ValueError("Only a planned build says how to play. Change the one your character follows.")
        if not isinstance(play, dict) or set(play) - set(PLAY) or \
                any(not isinstance(v, str) or len(v) > 4000 for v in play.values()):
            raise ValueError("Write at most 4000 letters for each kind of fight.")
        state["play"] = {k: play.get(k, "").strip() for k in PLAY if play.get(k, "").strip()}
        self.store.save(id, state, "How to play")

    @_in_engine
    def update(self, id: int, values: dict) -> None:
        """Simple settings: name, level, penalty, priority, combat situation, target build."""
        def edit(state):
            for key, v in values.items():
                if key == "name":
                    state["name"] = state["build"]["name"] = self._name(v)
                elif key == "level" and type(v) is int and 1 <= v <= 100:
                    state["level"] = v
                elif key == "penalty" and type(v) is int and v in char.PENALTIES:
                    state["penalty"] = v
                elif key == "focus" and v in char.FOCUS:
                    state["focus"] = v
                elif key == "enemy" and v in char.ENEMIES:
                    state["enemy"] = v
                elif key == "conditions" and isinstance(v, list) and set(v) <= set(char.CONDITIONS):
                    state["conditions"] = sorted(v)
                elif key == "ascendancy" and (v == "" or self.tree.ascendancies.get(v, (None,))[0] == state["class"]):
                    char.set_ascendancy(state, v)
                elif key == "guide":
                    state["guide"] = self._follow(v, id)
                else:
                    raise ValueError(f"This value is not valid: {key}.")
        words = {"name": "Renamed", "level": f"Level {values.get('level')}", "penalty": "Resistance penalty", "focus": "Priority",
                 "conditions": "Combat conditions", "enemy": "Enemy", "ascendancy": "Ascendancy", "guide": "Target changed"}
        self._change(id, ", ".join(words.get(k, k) for k in values), edit)

    @_in_engine
    def quest(self, id: int, reward: str, value) -> None:
        self.campaign.check(reward, value)

        def edit(state):
            if value is False:
                state["quests"].pop(reward, None)
            else:
                state["quests"][reward] = value
        self._change(id, f"Reward: {self.campaign.by_id[reward]['who']}", edit)

    @_in_engine
    def take(self, id: int, nodes: list[str] | None = None, node: int | None = None) -> None:
        """Takes a suggested path, or a passive and the shortest path to it."""
        state = self.store.state(id)
        attribute = self._attribute(state)
        if nodes is None:
            internal = next((a for a in self.tree.ascendancies if self.sid.get(node, "").startswith(f"Ascendancy{a}")), None)
            first = internal and not state["build"]["ascendancy"]  # its first passive also chooses it
            self._load(state | {"build": state["build"] | {"ascendancy": internal}} if first else state)
            nodes = self.advisor.path(node)
        if not nodes or any(n not in self.tree.by_string_id for n in nodes):
            raise ValueError("This passive is already taken or cannot be reached.")
        ids = [self.tree.by_string_id[n] for n in nodes]
        have = self._taken(state)
        if len(char.connected(have | self._starts_of(state), [n for n in ids if n not in have], self.links)) < len(set(ids) - have):
            raise ValueError("This path no longer connects to the character's tree.")
        self._change(id, f"Took {self._named(nodes[-1])['name']}", lambda s: char.allocate(s, self.tree, nodes, attribute))

    @_in_engine
    def refund(self, id: int, node: int) -> None:
        """Refunds a passive, and those no longer connected to the tree without it."""
        state = self.store.state(id)
        have = self._taken(state)
        if node not in have:
            raise ValueError("This passive is not taken.")
        kept = set(char.connected(self._starts_of(state), sorted(have - {node}), self.links))
        self._change(id, f"Refunded {self.tree.nodes[str(node)]['name']}", lambda s: char.refund(s, [self.sid[n] for n in have - kept]))

    @_in_engine
    def attribute(self, id: int, node: int, attribute: str) -> None:
        self._change(id, f"{attribute} passive", lambda s: char.set_attribute(s, self.sid.get(node, ""), attribute))

    @_in_engine
    def equip(self, id: int, slot: str, text: str | None) -> None:
        what, raw = f"Emptied {slot}", None
        if text:
            raw = text.strip().replace("\r\n", "\n")
            self._load(self.store.state(id))
            found = self.advisor.compare(raw, .5)
            if not found or slot not in [s["slot"] for s in found["slots"]]:
                raise ValueError("This item does not fit in that slot.")
            what = f"Equipped {found['item']['name']}"
        self._change(id, what, lambda s: self._equip(s, slot, raw))

    def _is_slot(self, slot: str) -> bool:
        return slot in char.SLOTS or char.is_jewel(slot) and int(slot[6:]) in self.sid

    def _equip(self, state: dict, slot: str, raw: str | None) -> None:
        if char.is_jewel(slot) and self._is_slot(slot):
            char.set_jewel(state, self.sid[int(slot[6:])], raw)
        else:
            char.equip(state, slot, raw)

    @_in_engine
    def reroll(self, id: int, slot: str, values: dict, quality: int | None = None) -> None:
        """Changes the values of the modifiers of a worn item, not the modifiers themselves, and its quality."""
        numbers = {int(i): v for i, v in values.items()}
        if not self._is_slot(slot) or not all(isinstance(v, list) and all(type(n) in (int, float) for n in v) for v in numbers.values()):
            raise ValueError("These values cannot be read.")
        if quality is not None and (type(quality) is not int or not 0 <= quality <= QUALITY):
            raise ValueError(f"Quality goes from 0 to {QUALITY}%.")
        self._load(self.store.state(id))
        found = self.advisor.reroll(slot, numbers, quality)
        if "error" in found:
            raise ValueError(found["error"])
        self._change(id, f"Changed values on {slot}", lambda s: self._equip(s, slot, found["raw"]))

    @_in_engine
    def runes(self, id: int, slot: str, index: int) -> list[dict]:
        """Runes that fit a socket of a worn item, with their effect and picture."""
        state = self.store.state(id)

        def compute():
            self._load(state)
            found = self.advisor.runes(slot, index, char.FOCUS[state["focus"]]) if slot in char.SLOTS and type(index) is int else None
            if found is None:
                raise ValueError("This item does not have that socket.")
            return [r | {"art": self.pictures.get("base", r["name"])} for r in found]
        return self._remember(state, f"runes {slot} {index}", compute)

    @_in_engine
    def sockets(self, id: int, slot: str, runes: list[str]) -> None:
        """Changes how many sockets a worn item has, and what they hold ("None": empty)."""
        if slot not in char.SLOTS or not isinstance(runes, list) or not all(isinstance(r, str) for r in runes):
            raise ValueError("These sockets cannot be read.")
        self._load(self.store.state(id))
        found = self.advisor.sockets(slot, runes)
        if "error" in found:
            raise ValueError(found["error"])
        self._change(id, f"Changed runes on {slot}", lambda s: char.equip(s, slot, found["raw"]))

    def newer(self, now: bool = False) -> dict:
        """The version to install, if there is one, and how its installation is going."""
        found = release.newer(self.store, now) or {}
        updated, self._updated = self._updated, None
        return found | {"update": self.updater.state, "possible": "file" in found and self.updater.possible(), "updated": updated}

    def update_program(self) -> None:
        found = release.newer(self.store)
        if not found or "file" not in found or not self.updater.possible():
            raise ValueError("This version cannot be installed from here. Open its download page instead.")
        self.updater.start(found["file"])

    @_in_engine
    def skills(self, id: int, skills: list[dict]) -> None:
        """Replaces all gems: [{name, level, supports: [name]}]."""
        found = self._skill_list(skills, self.store.state(id))
        self._change(id, "Skill gems", lambda state: state["build"].update(skills=found))

    def _skill_list(self, skills: list[dict], state: dict | None = None) -> list[dict]:
        """Gems of the interface -> gems of a .build file. A gem the character has stays, even if a patch removed it from PoB."""
        owned = {self._gem(i): i for s in (state["build"]["skills"] if state else []) for i in (s["id"], *_support_ids(s))}

        def gem(name: str, support: bool) -> str:
            found = self.gem_ids.get((name, support))
            if not found and support:  # a "meta" gem (Cast on Critical) holds a skill
                found = self.gem_ids.get((name, False))
            found = found or owned.get(name)
            if not found:
                raise ValueError(f"Path of Building does not have a {'support' if support else 'skill'} gem called “{name}”.")
            return found

        out = []
        for s in skills:
            level = s.get("level")
            if level is not None and not (type(level) is int and 1 <= level <= 40):
                raise ValueError("A gem level goes from 1 to 40.")
            entry = {"id": gem(s["name"], False)}
            if level:
                entry["additional_text"] = f"Level {level}"
            if s.get("supports"):
                entry["support_skills"] = [gem(x, True) for x in dict.fromkeys(s["supports"])]
            if isinstance(s.get("part"), str) and re.fullmatch(r"\w+/\d+", s["part"]):
                entry["part"] = s["part"]
            out.append(entry)
        return out

    def _parse(self, text: str) -> dict:
        """Reads a PoB export code, or the content of a .build file (which does not give the level)."""
        text = text.strip()
        if text.startswith("{"):
            try:
                d = json.loads(text)
                data = {"ascendancy": d.get("ascendancy") or "", "passives": d.get("passives") or [], "skills": d.get("skills") or [],
                        "inventory_slots": d.get("inventory_slots") or [], "level": None}
                return data | {"class": self.tree.ascendancies.get(data["ascendancy"], (None,))[0]}
            except (ValueError, AttributeError, TypeError):
                raise ValueError("This .build file cannot be read.") from None
        try:
            xml = decode_pob_code(text)
        except Exception:  # base64, zlib or UTF-8: the code is damaged, or is not one
            raise ValueError("This is not a Path of Building code. In PoB: Import/Export Build, Generate, then Copy.") from None
        if "<PathOfBuilding2" not in xml:
            raise ValueError("This code is not from Path of Building for Path of Exile 2.")
        self._loaded = None
        self.engine.load_xml(xml)
        self.engine.recalc()
        return self.advisor.export()

    def _fill(self, state: dict, found: dict) -> None:
        state["class"], state["level"] = found["class"] or state["class"], found["level"] or state["level"]
        state["build"] |= {k: found[k] for k in ("ascendancy", "passives", "skills")} | {"inventory_slots": found.get("inventory_slots", [])}
        for i in found.get("items", []):
            if self._is_slot(i["slot"]):
                self._equip(state, i["slot"], i["raw"])

    @_in_engine
    def import_build(self, id: int, text: str) -> None:
        """Replaces passives, gems and items with those of an imported build."""
        found = self._parse(text)
        self._change(id, "Imported a build", lambda s: self._fill(s, found))

    @_in_engine
    def restore(self, id: int, entry: int) -> None:
        state, at = self.store.past_state(id, entry)

        def edit(current):
            current.clear()
            current.update(state)
        self._change(id, f"Went back to {at}", edit)

    def export(self, id: int) -> tuple[str, str]:
        """.build file of the character, without our additions, for the game's Build Planner."""
        items, state = self.character(id)["stage"]["items"], self.store.state(id)
        build, worn = state["build"], {i["slot"]: i for i in items}
        build["inventory_slots"] = [e for e in build["inventory_slots"] if e["inventory_id"] != "Jewel"]  # unknown to the game's file
        for s in build["skills"]:
            s.pop("part", None)
        for e in build["inventory_slots"]:
            item = worn.get(SLOT_MAP.get((e["inventory_id"], e.get("slot_x", 0))))
            if e.pop("raw", None) and item:
                if item["rarity"] == "UNIQUE":
                    e["unique_name"] = item["name"].split(", ")[0]
                lines = item["implicits"] + [m["line"] for m in item["mods"]]
                e["additional_text"] = "\n".join([item["base"], *(f"{n}. {l}" for n, l in enumerate(lines, 1))])
        if not build["ascendancy"]:
            del build["ascendancy"]
        return re.sub(r'[\\/:*?"<>|]+', "-", state["name"]) + ".build", json.dumps(build, ensure_ascii=False, indent=1)

    def backup(self) -> str:
        """All characters and builds of the league, to keep them or move them to another computer."""
        return json.dumps({"league": self.league.id, "builds": [
            {"id": c["id"], "state": self.store.state(c["id"])} for c in self.store.characters(self.league.id)]}, ensure_ascii=False, indent=1)

    @_in_engine
    def add_backup(self, text: str) -> None:
        """Adds the builds of a copy. Those already here do not change."""
        try:
            builds = json.loads(text)["builds"]
            states = {b["id"]: char.new(self._name(b["state"]["name"]), b["state"]["class"]) | b["state"] for b in builds}
            for s in states.values():
                self._load(s)  # nothing is added if a single one cannot be read
        except Exception:
            raise ValueError("This is not a copy of your builds, or it is damaged.") from None
        old = self.store.characters(self.league.id)
        have = {json.dumps(self.store.state(c["id"]) | {"guide": None}, sort_keys=True): c["id"] for c in old}
        ids = {}
        for i, s in states.items():
            same = have.get(json.dumps(s | {"guide": None}, sort_keys=True))
            ids[i] = same or self.store.create(self.league.id, s, "Added from a copy")
        for i, s in states.items():  # target builds were given a new number
            if ids[i] not in have.values() and "plan" in (s.get("guide") or {}):
                aim = ids.get(s["guide"]["plan"])
                self.store.save(ids[i], s | {"guide": aim and {"plan": aim}}, "Added from a copy")

    # --- game log ---------------------------------------------------------
    def _log_path(self) -> Path | None:
        if custom := self.store.get("log-path"):
            return Path(custom) if Path(custom).is_file() else None
        if not self._log_searched:
            self._default_log, self._log_searched = game_log.find(), True
        return self._default_log

    def _log(self) -> Path | None:
        """Log to read, if the player agreed to it."""
        return self._log_path() if self.store.get("log-on", False) else None

    def set_log(self, on: bool, path: str | None = None) -> None:
        missing = ValueError("The game log was not found. Give the full path of Client.txt, in the logs folder of the game.")
        if path:
            file = Path(path.strip().strip('"'))
            if file.name.lower() != "client.txt" or not file.is_file():
                raise missing
            self.store.set("log-path", str(file))
        log = self._log_path()
        if on and not log:
            raise missing
        self.store.set("log-on", bool(on))
        if on:
            for c in self.store.characters(self.league.id):  # we start from now
                self.store.set(f"log:{c['id']}", log.stat().st_size)

    def live(self, id: int) -> dict:
        """Current zone, and changes read in the log since the player's last answer."""
        log, state = self._log(), self.store.state(id)
        if not log:
            return {"on": False, "found": self._log_path() is not None}
        now = game_log.read(log, max(0, log.stat().st_size - SCENE_TAIL))
        here = [r for r in self.campaign.missing(state["quests"]) if now.scene and now.scene in (r["area"], r.get("turnIn"))]
        return {"on": True, "scene": now.scene, "sceneLevel": now.scene_level, "here": here, "changes": self._changes(id, state, log)}

    def _taken(self, state: dict) -> set[int]:
        return {self.tree.by_string_id[p["id"]] for p in state["build"]["passives"] if p["id"] in self.tree.by_string_id}

    def _starts_of(self, state: dict) -> set[int]:
        """Starts of the tree for the class and ascendancy. Without an ascendancy, all those of the class are possible."""
        chosen = self.tree.ascendancies.get(state["build"]["ascendancy"], (None, None))[1]
        own = [a for c, a in self.tree.ascendancies.values() if c == state["class"] and chosen in (None, a)]
        return {n for n, names in self.starts.items() if names & {state["class"], *own}}

    def _changes(self, id: int, state: dict, log: Path, stop: int | None = None) -> dict | None:
        found = game_log.read(log, self.store.get(f"log:{id}", log.stat().st_size), stop)
        have = self._taken(state)
        ids = lambda names: [self.tree.by_string_id[i] for i in names if i in self.tree.by_string_id]
        refunded = [n for n in ids(found.refunded) if n in have]
        new = char.connected((have | self._starts_of(state)) - set(refunded), [n for n in ids(found.allocated) if n not in have], self.links)
        level = {n.casefold(): v for n, v in found.levels.items()}.get(state["name"].casefold(), 0)
        node = lambda n: self._named(self.sid[n]) | {"attribute": bool(self.tree.nodes[str(n)].get("isAttribute"))}
        points = [{"scene": scene, "points": n, "rewards": r} for scene, n in found.points
                  if (r := self.campaign.points_from(state["quests"], scene, n))]
        out = {"end": found.end, "level": level if level > state["level"] else None, "allocated": [node(n) for n in new],
               "refunded": [node(n) for n in refunded], "points": points}
        return out if any(out[k] for k in ("level", "allocated", "refunded", "points")) else None

    @_in_engine
    def apply_log(self, id: int, end: int, accept: bool, attributes: dict, rewards: list[str]) -> None:
        """Applies (or dismisses) the changes shown, read up to position `end`."""
        log, state = self._log(), self.store.state(id)
        if not log:
            raise ValueError("The game log is not followed.")
        changes = accept and self._changes(id, state, log, end)
        if changes:
            usual = self._attribute(state)
            for r in rewards:
                self.campaign.check(r, True)

            def edit(s):
                s["level"] = changes["level"] or s["level"]
                char.refund(s, [n["sid"] for n in changes["refunded"]])
                for n in changes["allocated"]:
                    choice = attributes.get(n["sid"], usual)
                    if choice not in char.ATTRIBUTES:
                        raise ValueError("Choose Strength, Dexterity or Intelligence.")
                    char.allocate(s, self.tree, [n["sid"]], choice)
                s["quests"] |= {r: True for r in rewards}
            self._change(id, "From the game log", edit)
        self.store.set(f"log:{id}", end)
