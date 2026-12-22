"""What to do now: next passives, gems and gear to replace, and whether an item found is better."""
from __future__ import annotations

import copy

from ..builds.build_file import BuildFile
from ..builds.importer import load_into_engine
from ..sheet.assets import gem_cards
from . import character as char
from .core import in_engine, support_ids
from .options import Options

ROUTE_POINTS = 12, 40  # shortest and longest suggested route
ROUTE_AHEAD = 10  # points shown after the ones to spend now


class Advice(Options):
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

    def gear(self, id: int) -> list[dict]:
        state = self.store.state(id)

        def compute():
            self._load(state)
            return self.advisor.gear(char.FOCUS[state["focus"]])
        return self._remember(state, "gear", compute)

    @in_engine
    def compare(self, id: int, text: str) -> dict:
        return self._compare(self.store.state(id), text)

    @in_engine
    def unique(self, name: str) -> dict:
        """Text of a unique known to PoB, with average values."""
        if not (text := self.advisor.unique(name)):
            raise ValueError(f"Path of Building does not have a unique called “{name}”. Copy yours in game instead.")
        return {"text": text}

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
            owned = support_ids(state["build"]["skills"][index]) if index is not None else []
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
