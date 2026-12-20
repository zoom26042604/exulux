"""Loot filter that highlights the items of a build, act by act, in front of the filter the player already uses.

The game reads filters from Documents/My Games/Path of Exile 2. Filters chosen on the website are kept in its
OnlineFilters folder; their first lines carry their name ("#name:")."""
from __future__ import annotations

import ctypes
import sys
import uuid
from pathlib import Path

NAME = "Exulux"
# White items of the right base are only marked: they drop often, and are worth an orb only now and then
QUIET = ["SetTextColor 64 224 208 255", "SetBorderColor 64 224 208 255"]
STYLE = ["SetFontSize 45", "SetTextColor 64 224 208 255", "SetBorderColor 64 224 208 255", "SetBackgroundColor 0 40 40 230",
         "PlayAlertSound 2 300", "PlayEffect Cyan", "MinimapIcon 0 Cyan Star"]


def documents() -> Path:
    """The Documents folder, wherever Windows put it (OneDrive moves it)."""
    if sys.platform == "win32":
        guid = uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7")  # FOLDERID_Documents
        path = ctypes.c_wchar_p()
        buf = (ctypes.c_byte * 16).from_buffer_copy(guid.bytes_le)
        if ctypes.windll.shell32.SHGetKnownFolderPath(buf, 0, None, ctypes.byref(path)) == 0:
            try:
                return Path(path.value)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(path)
    return Path.home() / "Documents"


def folder() -> Path:
    return documents() / "My Games" / "Path of Exile 2"


def _name(file: Path) -> str | None:
    with file.open(encoding="utf-8", errors="replace") as f:
        for _ in range(20):
            line = f.readline()
            if line.startswith("#name:"):
                return line[6:].strip()
    return None


def bases(where: Path | None = None) -> list[dict]:
    """Filters the player can keep after the build's own lines, the most recent first."""
    where = where or folder()
    found = [(f, f.stem) for f in where.glob("*.filter") if f.stem != NAME]
    found += [(f, f"{n} (website)") for f in (where / "OnlineFilters").glob("*") if f.is_file() and (n := _name(f))]
    used = _in_use(where)
    found.sort(key=lambda x: (x[0].name != used and x[0].stem != used, -x[0].stat().st_mtime))
    return [{"id": str(f.relative_to(where)), "name": f"{n}, in use" if used in (f.name, f.stem) else n} for f, n in found]


def _in_use(where: Path) -> str | None:
    """The filter the game loads, from its settings: the file of a website filter, or the name of one of the folder."""
    for config in where.glob("*_Config.ini"):
        for line in config.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("item_filter="):
                return line[12:].strip() or None
    return None


def _quoted(names) -> str:
    return " ".join(f'"{n}"' for n in sorted(set(names)))


def blocks(stages: list[dict]) -> str:
    """One block per act: the bases and runes of its gear to aim for, while the area level is that act's."""
    out = []

    def block(label, area, conditions, style):
        out.append("\n".join([f"Show # {NAME}: {label}", *(f"\t{x}" for x in area + conditions), *(f"\t{x}" for x in style)]))
    for s in stages:
        area = [f"AreaLevel >= {s['from']}"] + ([f"AreaLevel <= {s['to']}"] if s.get("to") else [])
        if s["runes"]:
            block(f"runes of {s['label']}", area, [f"BaseType == {_quoted(s['runes'])}"], STYLE)
        if s["bases"]:
            block(f"gear of {s['label']}", area, ["Rarity Magic Rare Unique", f"BaseType == {_quoted(s['bases'])}"], STYLE)
            block(f"white bases of {s['label']}", area, ["Rarity Normal", f"BaseType == {_quoted(s['bases'])}"], QUIET)
    return "\n\n".join(out)


def write(build: str, stages: list[dict], base: str | None, where: Path | None = None) -> Path:
    """Writes Exulux.filter: the build's lines first, then the chosen filter unchanged."""
    where = where or folder()
    if not where.is_dir():
        raise ValueError("The folder of Path of Exile 2 was not found in your Documents. Start the game once, then try again.")
    kept = ""
    if base:
        file = (where / base).resolve()
        if where.resolve() not in file.parents or not file.is_file():
            raise ValueError("This filter was not found.")
        kept = file.read_text(encoding="utf-8", errors="replace")
    head = (f"# {NAME}: the gear to aim for in {build}, act by act. Made by Exulux; save it again after you change the build.\n"
            f"# Then: {('the filter ' + _name_or(base, where)) if base else 'the game shows everything else as usual'}.\n")
    target = where / f"{NAME}.filter"
    target.write_text(f"{head}\n{blocks(stages)}\n\n{kept}", encoding="utf-8")
    return target


def _name_or(base: str, where: Path) -> str:
    return next((b["name"] for b in bases(where) if b["id"] == base), base)
