"""The campaign (leagues/<id>/campaign.json): its permanent rewards, and the steps of each act.

`quests` maps the id of a reward already taken to `true`, or to the number of the chosen option.
"""
from __future__ import annotations

import json
import re

from ..league import League


class Campaign:
    def __init__(self, rewards: list[dict], acts: list[dict] | None = None, drops: dict | None = None, extras: list[dict] | None = None,
                 loot: dict | None = None):
        self.rewards, self.acts, self.drops, self.extras, self.loot = rewards, acts or [], drops or {}, extras or [], loot or {}
        for a in self.acts:
            seen: dict[str, int] = {}
            for s in a["steps"]:  # a zone can come back later in the act
                n = seen[s["area"]] = seen.get(s["area"], 0) + 1
                s["id"] = f"{a['act']} {s['area']}" + (f" {n}" if n > 1 else "")
        self.by_id = {r["id"]: r for r in rewards}

    @classmethod
    def load(cls, league: League) -> Campaign:
        def read(name: str) -> dict:
            file = league.folder / name
            return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        data = read("campaign.json")
        return cls(data.get("rewards", []), data.get("acts"), data.get("drops"), read("extras.json").get("skills"), read("loot.json"))

    # --- what can be found, and when ---------------------------------------
    def allows(self, kind: str, level: int) -> int:
        """Best value of this kind an area of this level gives. A league without this data sets no limit."""
        steps = self.drops.get(kind)
        return max((v for at, v in steps if at <= level), default=0) if steps else 99

    def found_from(self, kind: str, value: int) -> int:
        """First area level that gives this value."""
        return min((at for at, v in self.drops.get(kind, []) if v >= value), default=1)

    def reach(self, act: int) -> int:
        """Area level to count on in an act. What only drops in its last area belongs to the next act."""
        top = next((a["levels"][1] for a in self.acts if a["act"] == act), 0)
        return max(1, top - 1)

    def base_level(self, act: int) -> int:
        """Highest level of a base to count on in an act: a player who does not trade needs time to find it, or to see it at a vendor."""
        top = next((a["levels"][1] for a in self.acts if a["act"] == act), 0)
        return max(1, top - self.drops.get("bases", {}).get("margin", 0))

    def spirit(self, act: int) -> int:
        """Spirit from the permanent rewards, up to the end of an act."""
        return sum(int(m[1]) for r in self.rewards if r["act"] <= act for line in r.get("mods", []) if (m := re.fullmatch(r"\+(\d+) to Spirit", line)))

    def penalty(self, level: int) -> int:
        """Resistance penalty of a character playing in areas of this level: the one the last finished act left."""
        done = [a for a in self.acts if a["levels"][1] < level or a is self.acts[-1] and a["levels"][1] == level]
        return done[-1].get("penalty", 0) if done else 0

    def check(self, id: str, value) -> None:
        """Refuses a choice that does not exist."""
        reward = self.by_id.get(id)
        options = reward and reward.get("options")
        valid = value is False or (type(value) is int and 0 <= value < len(options) if options else value is True)
        if not reward or not valid:
            raise ValueError("This campaign reward or choice does not exist.")

    def mods(self, quests: dict) -> list[str]:
        """Bonus lines already earned."""
        out = []
        for r in self.rewards:
            if (got := quests.get(r["id"])) is not None:
                out += r["options"][got] if "options" in r else r.get("mods", [])
        return out

    def points(self, quests: dict) -> int:
        return sum(r.get("points", 0) for r in self.rewards if r["id"] in quests)

    def missing(self, quests: dict) -> list[dict]:
        return [r for r in self.rewards if r["id"] not in quests]

    def points_from(self, quests: dict, scene: str | None, points: int) -> list[str]:
        """Rewards that may explain points received in this zone, the most precise first."""
        missing = [r for r in self.missing(quests) if r.get("points") == points]
        return ([r["id"] for r in missing if r["area"] == scene] or [r["id"] for r in missing if r.get("turnIn") == scene]
                or [r["id"] for r in missing])
