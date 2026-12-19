"""Leagues du jeu : leagues/<id>/league.json est la seule source des versions (arbre, PoB, patchs)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .paths import LEAGUES


@dataclass(frozen=True)
class League:
    id: str
    name: str
    start: str
    end: str | None  # None tant que la league est en cours
    tree_version: str
    pob_commit: str
    patches: list[dict]  # du plus ancien au plus récent
    builds: Path

    @classmethod
    def load(cls, folder: Path) -> "League":
        d = json.loads((folder / "league.json").read_text(encoding="utf-8"))
        return cls(id=d["id"], name=d["name"], start=d["start"], end=d["end"], tree_version=d["treeVersion"],
                   pob_commit=d["pobCommit"], patches=sorted(d["patches"], key=lambda p: p["date"]),
                   builds=folder / "builds")

    @property
    def game_version(self) -> str:
        """Dernier patch noté, ex. « 1.0.0c Hotfix 5 »."""
        if not self.patches:
            return self.id
        last = self.patches[-1]
        return last["version"] + (f" Hotfix {last['hotfix']}" if last.get("hotfix") else "")


def all_leagues(root: Path = LEAGUES) -> list[League]:
    return sorted((League.load(f.parent) for f in root.glob("*/league.json")), key=lambda x: x.start)


def active_league(root: Path = LEAGUES) -> League:
    """La league en cours : celle qui n'a pas de date de fin."""
    active = [x for x in all_leagues(root) if x.end is None]
    if len(active) != 1:
        found = ", ".join(x.id for x in active) or "aucune"
        raise RuntimeError(f"Il faut exactement une league sans date de fin dans {root} (trouvé : {found}).")
    return active[0]
