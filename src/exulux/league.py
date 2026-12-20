"""Game leagues: leagues/<id>/league.json is the only source of versions (tree, PoB, patches)."""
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
    end: str | None  # None while the league is running
    tree_version: str
    pob_commit: str
    pob_date: str
    patches: list[dict]  # from oldest to newest
    folder: Path

    @classmethod
    def load(cls, folder: Path) -> League:
        d = json.loads((folder / "league.json").read_text(encoding="utf-8"))
        return cls(id=d["id"], name=d["name"], start=d["start"], end=d["end"], tree_version=d["treeVersion"],
                   pob_commit=d["pobCommit"], pob_date=d["pobDate"],
                   patches=sorted(d["patches"], key=lambda p: p["date"]),
                   folder=folder)

    @property
    def pob_may_be_late(self) -> bool:
        """True if a patch came out after the PoB version in use. False does not prove that PoB is up to date."""
        return bool(self.patches) and self.patches[-1]["date"] > self.pob_date

    @property
    def game_version(self) -> str:
        """Latest recorded patch, e.g. "1.0.0c Hotfix 5"."""
        if not self.patches:
            return self.id
        last = self.patches[-1]
        return last["version"] + (f" Hotfix {last['hotfix']}" if last.get("hotfix") else "")


def edit(folder: Path, **changes) -> None:
    """Changes fields of league.json without touching the rest."""
    f = folder / "league.json"
    d = json.loads(f.read_text(encoding="utf-8")) | changes
    text = json.dumps(d, ensure_ascii=False, indent=2)
    text = re.sub(r"\{\n\s+(\"version\".*?)\n\s+\}", lambda m: "{" + re.sub(r"\n\s+", " ", m[1]) + "}", text, flags=re.DOTALL)
    f.write_text(text + "\n", encoding="utf-8", newline="\n")


def all_leagues(root: Path = LEAGUES) -> list[League]:
    return sorted((League.load(f.parent) for f in root.glob("*/league.json")), key=lambda x: x.start)


def active_league(root: Path = LEAGUES) -> League:
    """The current league: the one without an end date."""
    active = [x for x in all_leagues(root) if x.end is None]
    if len(active) != 1:
        found = ", ".join(x.id for x in active) or "aucune"
        raise RuntimeError(f"There must be exactly one league without an end date in {root} (found: {found}).")
    return active[0]


def create(id: str, name: str, start: str, tree_version: str, root: Path = LEAGUES) -> Path:
    """Starts a league with the PoB version of the previous one (`exulux update` will move it forward)."""
    if not re.fullmatch(r"\d+(\.\d+)+", id):
        raise RuntimeError(f"Invalid league id: {id} (expected: 1.1)")
    known = all_leagues(root)
    if running := [x.id for x in known if x.end is None]:
        raise RuntimeError(f"League {running[0]} is still running: close it with `uv run exulux league close`.")
    if id in [x.id for x in known]:
        raise RuntimeError(f"League {id} already exists.")
    folder = root / id
    folder.mkdir(parents=True)
    (folder / "league.json").write_text("{}", encoding="utf-8")
    edit(folder, id=id, name=name, start=start, end=None, treeVersion=tree_version,
         pobCommit=known[-1].pob_commit, pobDate=known[-1].pob_date, patches=[])
    return folder
