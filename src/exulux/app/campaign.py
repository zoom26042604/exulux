"""The campaign (leagues/<id>/campaign.json): its permanent rewards, and the steps of each act.

`quests` maps the id of a reward already taken to `true`, or to the number of the chosen option.
"""
from __future__ import annotations

import json

from ..league import League


class Campaign:
    def __init__(self, rewards: list[dict], acts: list[dict] | None = None):
        self.rewards, self.acts = rewards, acts or []
        for a in self.acts:
            seen: dict[str, int] = {}
            for s in a["steps"]:  # a zone can come back later in the act
                n = seen[s["area"]] = seen.get(s["area"], 0) + 1
                s["id"] = f"{a['act']} {s['area']}" + (f" {n}" if n > 1 else "")
        self.by_id = {r["id"]: r for r in rewards}

    @classmethod
    def load(cls, league: League) -> Campaign:
        file = league.folder / "campaign.json"
        data = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        return cls(data.get("rewards", []), data.get("acts"))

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
