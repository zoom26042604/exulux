"""Récompenses permanentes de la campagne (leagues/<id>/campaign.json).

`quests` associe l'identifiant d'une récompense obtenue à `true`, ou au numéro de l'option choisie.
"""
from __future__ import annotations

import json

from ..league import League


class Campaign:
    def __init__(self, rewards: list[dict]):
        self.rewards = rewards
        self.by_id = {r["id"]: r for r in rewards}

    @classmethod
    def load(cls, league: League) -> "Campaign":
        file = league.folder / "campaign.json"
        return cls(json.loads(file.read_text(encoding="utf-8"))["rewards"] if file.exists() else [])

    def check(self, id: str, value) -> None:
        """Refuse un choix qui n'existe pas."""
        reward = self.by_id.get(id)
        options = reward and reward.get("options")
        valid = value is False or (type(value) is int and 0 <= value < len(options) if options else value is True)
        if not reward or not valid:
            raise ValueError("This campaign reward or choice does not exist.")

    def mods(self, quests: dict) -> list[str]:
        """Lignes de bonus obtenues."""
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
        """Récompenses qui peuvent expliquer des points reçus dans cette zone, la plus précise d'abord."""
        missing = [r for r in self.missing(quests) if r.get("points") == points]
        return ([r["id"] for r in missing if r["area"] == scene] or [r["id"] for r in missing if r.get("turnIn") == scene]
                or [r["id"] for r in missing])
