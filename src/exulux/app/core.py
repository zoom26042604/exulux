"""What every part of the application shares: the saved state, Path of Building in its own thread, and the results already known."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from functools import wraps
from importlib.metadata import version
from pathlib import Path
from threading import Lock
from typing import Any

from ..builds.importer import load_into_engine, slot_of
from ..league import League, active_league
from ..paths import FROZEN
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from ..sheet import icons
from ..sheet.art import GameArt
from ..sheet.assets import write_art, write_assets
from ..sheet.centre import Centre
from . import character as char
from . import release, screenshot
from .advisor import Advisor
from .ahead import Ahead, Behind
from .campaign import Campaign
from .diskcache import DiskCache
from .store import Store
from .worker import Paused, Worker
from .workshop import Workshop

MEMORY = 40  # results kept in memory


def in_engine(f):
    """PoB has a single global state: everything that touches it goes through the same thread."""
    @wraps(f)
    def run(self, *args, **kwargs):
        return self._ask(f, self, *args, **kwargs)
    return run


class Polite:
    """Lua functions that let the player go first each time one is called."""

    def __init__(self, lua, give_way) -> None:
        self._lua, self._give_way = lua, give_way

    def __getitem__(self, name: str):
        self._give_way()
        return self._lua[name]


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


def support_ids(skill: dict) -> list[str]:
    return [x if isinstance(x, str) else x["id"] for x in skill.get("support_skills", [])]


class Core:
    def __init__(self, assets: Path, store: Store | None = None, league: League | None = None, log: Path | None = None):
        self.league, self.store, self.assets = league or active_league(), store or Store(), assets
        self.campaign = Campaign.load(self.league)
        self._default_log, self._log_searched = log, log is not None
        self._thread, self._pictures_lock = Worker(), Lock()
        self.ahead, self.behind = Ahead(self), Behind()
        self._memo: dict[tuple, Any] = {}
        self._memo_lock = Lock()
        data = json.dumps([self.campaign.rewards, self.campaign.acts, self.campaign.drops, self.campaign.extras], sort_keys=True)  # changes with a data update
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

    @in_engine
    def _start(self) -> None:
        self.engine, self.tree = PobEngine(), TreeIndex(self.league.tree_version)
        self.engine.run("newBuild()")
        self.icons = write_assets(self.assets, self.engine, self.tree)
        self.centre = Centre(self.assets, self.icons, self.tree)
        self.centre.place(self.campaign.rewards)
        self.pictures = GameArt(self.assets / "items")
        self.pictures.allow(self.store.get("ask-pictures", True))
        self.advisor, self.workshop = Advisor(self.engine, self.campaign.drops.get("bases", {}).get("special")), Workshop(self.engine)
        for part in (self.advisor, self.workshop):  # both ask PoB many short questions: a calculation in advance can stop between two
            part._lua = Polite(part._lua, self._give_way)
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

    def _give_way(self) -> None:
        try:
            self._thread.give_way()
        except Paused:
            self._loaded = None  # the build in PoB may be half changed
            raise

    def _ask(self, f, *args, page: bool = False, **kwargs) -> Any:
        """Runs `f` in PoB's thread, after what it is already doing. From that thread, runs it at once: waiting for itself would never end."""
        if self._thread.inside():
            return f(*args, **kwargs)
        return self._thread.submit(_then_free, f, *args, page=page, ahead=self.behind.on, **kwargs).result()

    def close(self) -> None:
        self.ahead.stop()
        self._thread.shutdown()
        self._disk.close()

    def _target(self, state: dict) -> dict | None:
        aim = (state.get("guide") or {}).get("plan")
        try:
            plan = self.store.state(aim) if aim else None
        except LookupError:  # build deleted since then
            plan = None
        return plan and {"plan": aim, "name": plan["name"], "level": plan["level"], "key": self._key(plan),
                         "ascendancy": self.tree.ascendancies.get(plan["build"]["ascendancy"], (None, None))[1]}

    def _key(self, state: dict) -> str:
        """What PoB computes from: how to play is only text, and changing it computes nothing again."""
        return hashlib.md5(json.dumps({k: v for k, v in state.items() if k != "play"}, sort_keys=True).encode()).hexdigest()

    def _load(self, state: dict) -> list[str]:
        key = self._key(state)
        if not self._loaded or self._loaded[0] != key:
            self._give_way()
            self._loaded = None
            self._loaded = (key, load_into_engine(self.engine, char.to_build(state, self.campaign), self.tree))
        return self._loaded[1]

    def _remember(self, state: dict, what: str, compute) -> Any:
        """A result already known comes back at once, even while PoB calculates something else."""
        value = self._known(self._result_key(state, what))
        return copy.deepcopy(self._ask(self._compute, state, what, compute, page=True) if value is None else value)

    def _result_key(self, state: dict, what: str) -> tuple:
        target = self._target(state)  # advice also changes when the target build changes
        return self._key(state), what if self.pictures.allowed else f"{what}, no download", target and target["key"]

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

    def _picture(self, ascendancy: str | None, class_name: str) -> str | None:
        look = ascendancy or class_name
        if look not in self._art:
            self._art[look] = self._ask(write_art, ascendancy or "", class_name, self.assets, self.icons)
        return self._art[look]

    def _plan(self, state: dict) -> dict | None:
        """The build to follow: itself for a planned build, or the target of a character."""
        return state if state.get("plan") else self.store.state(t["plan"]) if (t := self._target(state)) else None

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
                        "supports": [self._gem(x) for x in support_ids(s)]} | ({"part": s["part"]} if s.get("part") else {}))
        return out

    def _named(self, sid: str) -> dict:
        id = self.tree.by_string_id[sid]
        return {"id": id, "sid": sid, "name": self.tree.nodes[str(id)]["name"]}

    def _taken(self, state: dict) -> set[int]:
        return {self.tree.by_string_id[p["id"]] for p in state["build"]["passives"] if p["id"] in self.tree.by_string_id}

    def _starts_of(self, state: dict) -> set[int]:
        """Starts of the tree for the class and ascendancy. Without an ascendancy, all those of the class are possible."""
        chosen = self.tree.ascendancies.get(state["build"]["ascendancy"], (None, None))[1]
        own = [a for c, a in self.tree.ascendancies.values() if c == state["class"] and chosen in (None, a)]
        return {n for n, names in self.starts.items() if names & {state["class"], *own}}

    def _slots(self, state: dict) -> list[dict]:
        return [{"slot": s, "entry": e} for e in state["build"]["inventory_slots"] if (s := slot_of(e, self.tree)) and self._is_slot(s)]

    def _is_slot(self, slot: str) -> bool:
        return slot in char.SLOTS or char.is_jewel(slot) and int(slot[6:]) in self.sid

    @in_engine
    def _mod_lines(self) -> list[str]:
        return self.workshop.lines()
