"""The build to follow, act by act: what to take, what to look for, and where it can drop."""
from __future__ import annotations

import copy
import json
import re

from ..sheet import extract, trade
from ..sheet.assets import add_pictures, gem_cards
from . import character as char
from . import lootfilter, vendor
from .core import Core, in_engine, support_ids

PLAY = ("packs", "rares", "bosses", "danger")  # kinds of fight of "How to play", in the order shown


class Goals(Core):
    def road(self, id: int) -> dict:
        """The campaign act by act: where to go, what to take, and what the build needs at each act."""
        state = self.store.state(id)
        plan = self._plan(state)
        acts = [a | {"steps": [s | {k: v for k in ("level", "bosses") if (v := self.areas.get((a["act"], s["area"]), {}).get(k))}
                               for s in a["steps"]]} for a in self.campaign.acts]
        if plan and acts:
            for act, needs in zip(acts, self._remember(plan, "road", lambda: self._needs(plan))):
                act["build"] = needs
        return {"acts": acts, "done": self.store.get(f"road:{id}", []), "name": plan and plan["name"], "own": bool(state.get("plan")),
                # The complete build: its passives, and the options it takes among the campaign rewards
                "passives": [self.tree.by_string_id[p["id"]] for p in plan["build"]["passives"] if p["id"] in self.tree.by_string_id] if plan else [],
                "quests": plan["quests"] if plan else {}}

    def goal(self, id: int, act: int = 0) -> dict | None:
        """What the build should look like at the end of an act, or when complete (0): gear, gems, passives and numbers."""
        plan = self._plan(self.store.state(id))
        if not plan:
            return None
        if act and act not in {a["act"] for a in self.campaign.acts}:
            raise ValueError("This act does not exist.")

        def compute() -> dict:
            state = self._stage_state(plan, act)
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
                    "skills": [n | {"from": self._used_from(self._first_entry(plan, s)), "key": "Persistent" not in (self.gem_bank.get(("skill", n["name"]), {}).get("tags") or "")}
                               for s, n in zip(state["build"]["skills"], self._skill_names(state))],
                    "limits": limits, "keys": self.campaign.allows("skillBar", 1) if self.campaign.drops.get("skillBar") else None,
                    "gems": gem_cards(self.engine, names, self.icons, self.pictures)}
        return self._remember(plan, f"goal {act}", compute) | {
            "play": {k: plan.get("play", {}).get(k, "") for k in PLAY}, "named": [s["name"] for s in self._skill_names(plan)]}

    def loot_filter(self, id: int, base: str | None) -> dict:
        """Saves a loot filter that highlights the gear to aim for, act by act: a whole one, or in front of the chosen filter."""
        if not self._plan(self.store.state(id)):
            raise ValueError("Choose a build to follow first, on the Builds page.")
        stages, low = [], 1
        for a in self.campaign.acts:
            g = self.goal(id, a["act"])
            stages.append(self._looked_for(g, f"act {a['act']}", a["levels"][0], a["levels"][1]))
            low = a["levels"][1] + 1
        g = self.goal(id, 0)
        stages.append(self._looked_for(g, "after the campaign", low, None))
        rest = lootfilter.whole(stages, self.campaign.loot, *self._bases_for(stages)) if base == lootfilter.OWN else None
        path = lootfilter.write(g["name"], stages, base or None, rest=rest)
        return {"path": str(path), "count": sum(len(s["bases"]) + len(s["uniques"]) + len(s["runes"]) for s in stages)}

    def general_filter(self) -> dict:
        """Saves the filter for all characters in the folder of the game."""
        return {"path": str(lootfilter.save_general(self.general_file()[1]))}

    def general_file(self) -> tuple[str, str]:
        """Name and text of one loot filter for all characters: it follows the area, not a build, so nothing has to be calculated."""
        ends = [a["levels"] for a in self.campaign.acts]
        stages = [{"label": f"act {a['act']}", "from": a["levels"][0], "to": a["levels"][1], "bases": [], "uniques": []} for a in self.campaign.acts]
        stages.append({"label": "after the campaign", "from": ends[-1][1] + 1, "to": None, "bases": [], "uniques": []})
        special, flasks = self._bases_for(stages)
        return lootfilter.GENERAL, lootfilter.general(lootfilter.whole(stages, self.campaign.loot, special, flasks, every=True))

    def _bases_for(self, stages: list[dict]) -> tuple[list[str], dict[str, int]]:
        """Adds to each act the kinds of gear its items belong to. Returns the bases found only in maps, and the level of each flask."""
        bases, classes = self._bases(), self.campaign.loot["classes"]
        for s in stages:
            kinds = [bases[n] for n in s["bases"] + s["uniques"] if n in bases]
            game = {classes.get(f"{k['type']} {k['sub']}") or classes.get(k["type"]) for k in kinds}
            s["arms"] = sorted(c for c in game if c and c not in ("Body Armours", "Helmets", "Gloves", "Boots", "Amulets", "Rings", "Belts"))
            s["defences"] = sorted({k["sub"] for k in kinds if k["type"] in ("Body Armour", "Helmet", "Gloves", "Boots") and k["sub"]})
            s["gem"] = max(1, self.campaign.allows("skillTier", s["from"]))
        return sorted(n for n, k in bases.items() if k["special"]), {n: k["level"] for n, k in bases.items() if k["type"] == "Flask" and k["sub"]}

    @in_engine
    def _bases(self) -> dict[str, dict]:
        """{name: {"type", "sub", "level", "special"}} of every base that drops."""
        return self.advisor.bases()

    def vendor_search(self, id: int, act: int | None = None) -> dict:
        """Text to paste in the search box of a vendor or the stash: it lights up the items with a modifier the build wants.
        Without `act`, for the act the character is in."""
        state = self.store.state(id)
        if not self._plan(state):
            raise ValueError("Choose a build to follow first, on the Builds page.")
        # the gear of the act the character is in: what helps at level 10 is not what the finished build wants
        if act is None:
            act = 0 if state.get("plan") else next((a["act"] for a in self.campaign.acts if state["level"] <= a["levels"][1]), 0)
        items = [i for i in self.goal(id, act)["stage"]["items"] if i.get("rarity") != "UNIQUE" and i.get("class") not in ("Flask", "Charm")]
        return {"act": act, "searches": vendor.searches(items, self._item_classes(), self._mod_lines())}

    def step(self, id: int, step: str, done: bool) -> None:
        """Ticks a step of the road. It changes no number, so it is not in the history."""
        if step not in {s["id"] for a in self.campaign.acts for s in a["steps"]}:
            raise ValueError("This step does not exist.")
        self.store.state(id)
        self.store.set(f"road:{id}", sorted(set(self.store.get(f"road:{id}", [])) - {step} | ({step} if done else set())))

    @in_engine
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
        # Flasks drop all the time: the filter would ring for each of them. A base improved at the bench drops as the plain one
        found = [(i.get("rarity") == "UNIQUE", i["base"].removeprefix("Runeforged ").removeprefix("Runemastered ")) for i in items
                 if i.get("base") and not i["slot"].startswith("Flask")]
        return {"label": label, "from": low, "to": high, "runes": runes,
                "bases": [b for unique, b in found if not unique], "uniques": [b for unique, b in found if unique]}

    def _stage_state(self, plan: dict, act: int) -> dict:
        """A planned build at the end of an act, or complete (0)."""
        if act:
            return self._at_act(plan, act)
        state = copy.deepcopy(plan)
        state["build"]["skills"] = [s for s in state["build"]["skills"] if self._in_use(s, state["level"])]
        return state

    def _at_act(self, plan: dict, act: int) -> dict:
        """A planned build, cut down to what a character has at the end of an act."""
        acts, needs = self.campaign.acts, self._remember(plan, "road", lambda: self._needs(plan))
        taken = {self.sid[i] for a, n in zip(acts, needs) if a["act"] <= act for p in n["passives"] + n["ascendancy"] for i in p["path"]}
        return self._remember(plan, f"act {act}", lambda: self._self_found(plan, act, self._cut(plan, act, taken)))

    def _self_found(self, plan: dict, act: int, state: dict) -> dict:
        """The gear of an act for a player who does not trade: ordinary bases, and few good modifiers on each item."""
        if not self.campaign.drops.get("itemMods"):
            return state
        level, mods = self.campaign.base_level(act), self.campaign.allows("itemMods", self.campaign.reach(act))
        self._load(plan)
        swap = self.advisor.out_of_reach(level)
        self._load(state)
        self._loaded = None  # the items change below, one after the other
        for i in self._slots(state):
            if raw := self.advisor.self_found(i["slot"], mods, level, i["slot"] in swap, char.FOCUS[plan["focus"]]):
                i["entry"]["raw"] = raw
        return state

    def _cut(self, plan: dict, act: int, taken: set[str], gear: dict[str, str] | None = None) -> dict:
        """A planned build at the end of an act, with these passives: level, rewards, skills and gear of then."""
        past = [a for a in self.campaign.acts if a["act"] <= act] or self.campaign.acts[:1]
        level = min(past[-1]["levels"][1], plan["level"])
        penalty = next((a.get("penalty", 0) for a in reversed(past) if a["levels"][0] <= level), 0)  # the act's, whatever the build was saved with
        state = copy.deepcopy(plan) | {"level": level, "penalty": penalty}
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
        found = {i["slot"]: self.advisor.earlier(i["slot"], level, self.campaign.allows("itemSockets", reach), self.campaign.allows("runeTier", reach), self.campaign.base_level(act))
                 for i in self._slots(plan)}
        return {slot: raw for slot, raw in found.items() if raw}

    @staticmethod
    def _first_entry(plan: dict, entry: dict) -> dict:
        """A build can have one entry per act for a skill, with other supports: the one that starts using it."""
        return min((s for s in plan["build"]["skills"] if s["id"] == entry["id"]), key=lambda s: s.get("level_interval", [1])[0], default=entry)

    def _used_from(self, entry: dict) -> int:
        """Level from which a skill of a build is used."""
        gem = self.gem_bank.get(("skill", self._gem(entry["id"])), {})
        return max(entry.get("level_interval", [1])[0], gem.get("from") or 1, self.campaign.found_from("skillTier", gem.get("tier") or 1))

    def _fit(self, entry: dict, reach: int, sockets: int) -> list[str]:
        """Supports a skill can have by then: those that drop, or the lesser version of the same one, in the order of the build."""
        tier, out = self.campaign.allows("supportTier", reach), []
        for id in support_ids(entry):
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
