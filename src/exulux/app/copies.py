"""Builds that come from elsewhere or go there: share codes, .build files, and the copy of every character."""
from __future__ import annotations

import json
import re

from ..builds.importer import SLOT_MAP
from . import character as char
from .changes import Changes
from .core import in_engine


class Copies(Changes):
    @in_engine
    def import_build(self, id: int, text: str) -> None:
        """Replaces passives, gems and items with those of an imported build."""
        found = self._parse(text)
        self._change(id, "Imported a build", lambda s: self._fill(s, found))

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

    @in_engine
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
