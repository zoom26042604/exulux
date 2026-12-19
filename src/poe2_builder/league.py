"""Leagues du jeu : leagues/<id>/league.json est la seule source des versions (arbre, PoB, patchs)."""
from __future__ import annotations

import json
import re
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
    pob_date: str
    patches: list[dict]  # du plus ancien au plus récent
    builds: Path
    archive: Path  # pages figées, créées en fin de league

    @classmethod
    def load(cls, folder: Path) -> "League":
        d = json.loads((folder / "league.json").read_text(encoding="utf-8"))
        return cls(id=d["id"], name=d["name"], start=d["start"], end=d["end"], tree_version=d["treeVersion"],
                   pob_commit=d["pobCommit"], pob_date=d["pobDate"],
                   patches=sorted(d["patches"], key=lambda p: p["date"]),
                   builds=folder / "builds", archive=folder / "archive")

    @property
    def folder(self) -> Path:
        return self.builds.parent

    @property
    def pob_may_be_late(self) -> bool:
        """Vrai si un patch est sorti après la version de PoB utilisée. Faux ne prouve pas que PoB est à jour."""
        return bool(self.patches) and self.patches[-1]["date"] > self.pob_date

    @property
    def game_version(self) -> str:
        """Dernier patch noté, ex. « 1.0.0c Hotfix 5 »."""
        if not self.patches:
            return self.id
        last = self.patches[-1]
        return last["version"] + (f" Hotfix {last['hotfix']}" if last.get("hotfix") else "")


def edit(folder: Path, **changes) -> None:
    """Modifie des champs de league.json sans toucher au reste."""
    f = folder / "league.json"
    d = json.loads(f.read_text(encoding="utf-8")) | changes
    text = json.dumps(d, ensure_ascii=False, indent=2)
    text = re.sub(r"\{\n\s+(\"version\".*?)\n\s+\}", lambda m: "{" + re.sub(r"\n\s+", " ", m[1]) + "}", text, flags=re.S)
    f.write_text(text + "\n", encoding="utf-8", newline="\n")


def all_leagues(root: Path = LEAGUES) -> list[League]:
    return sorted((League.load(f.parent) for f in root.glob("*/league.json")), key=lambda x: x.start)


def active_league(root: Path = LEAGUES) -> League:
    """La league en cours : celle qui n'a pas de date de fin."""
    active = [x for x in all_leagues(root) if x.end is None]
    if len(active) != 1:
        found = ", ".join(x.id for x in active) or "aucune"
        raise RuntimeError(f"Il faut exactement une league sans date de fin dans {root} (trouvé : {found}).")
    return active[0]


def create(id: str, name: str, start: str, tree_version: str, root: Path = LEAGUES) -> Path:
    """Commence une league avec la version de PoB de la précédente (`poe2 update` la fera avancer)."""
    if not re.fullmatch(r"\d+(\.\d+)+", id):
        raise RuntimeError(f"Identifiant de league invalide : {id} (attendu : 1.1)")
    known = all_leagues(root)
    if running := [x.id for x in known if x.end is None]:
        raise RuntimeError(f"La league {running[0]} est encore en cours : termine-la avec `uv run poe2 league close`.")
    if id in [x.id for x in known]:
        raise RuntimeError(f"La league {id} existe déjà.")
    folder = root / id
    (folder / "builds").mkdir(parents=True)
    (folder / "builds" / ".gitkeep").touch()
    (folder / "league.json").write_text("{}", encoding="utf-8")
    edit(folder, id=id, name=name, start=start, end=None, treeVersion=tree_version,
         pobCommit=known[-1].pob_commit, pobDate=known[-1].pob_date, patches=[])
    return folder
