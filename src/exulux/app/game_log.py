"""Reads the game log (Client.txt): zone, level, passives and quest points.

Only these lines are kept. Chat is ignored: its lines have a prefix (#, %, @, $, &) or the name of the player
before the colon, while messages from the game start with ": ".
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

_LINE = re.compile(r"^\S+ \S+ \d+ [0-9a-f]+ \[(?:INFO|DEBUG) Client \d+\] (.*)$")
_AREA = re.compile(r'Generating level (\d+) area "([^"]+)"')
_SCENE = re.compile(r"\[SCENE\] Set Source \[(.+)\]$")
_PASSIVE = re.compile(r"Successfully (un)?allocated passive skill id: ([^\s,]+), name: ")
_LEVEL = re.compile(r": (\S+) \(([^)]+)\) is now level (\d+)$")
_POINTS = re.compile(r": You have received (\d+) Passive Skill Points?\.$")
_LETTERS = str.maketrans({"ø": "o", "đ": "d", "ð": "d", "ł": "l", "ı": "i", "æ": "ae", "œ": "oe", "þ": "th"})  # letters that are not an accent on another
_NOT_A_ZONE = re.compile(r"^(\(null\)|\(unknown\)|Act \d+)$")


@dataclass
class Changes:
    end: int = 0  # where to read from next time
    scene: str | None = None
    scene_level: int | None = None
    areas: set[int] = field(default_factory=set)  # levels of the areas entered
    levels: dict[str, int] = field(default_factory=dict)  # last level announced for each name (party included)
    allocated: list[str] = field(default_factory=list)
    refunded: list[str] = field(default_factory=list)
    points: list[tuple[str | None, int]] = field(default_factory=list)  # (zone, count)


def read(file: Path, start: int = 0, stop: int | None = None) -> Changes:
    """Summary of the complete lines written from `start` on, and before `stop`."""
    size = file.stat().st_size
    out = Changes(end=start if start <= size else 0)  # log reset by the game
    net: dict[str, bool] = {}
    with file.open("rb") as f:
        f.seek(out.end)
        for raw in f:
            if not raw.endswith(b"\n") or stop is not None and out.end >= stop:
                break  # line still being written, or limit reached
            out.end += len(raw)
            m = _LINE.match(raw.decode("utf-8", "replace").rstrip())
            if not m:
                continue
            text = m[1]
            if a := _AREA.match(text):
                out.scene_level = int(a[1])
                out.areas.add(out.scene_level)
            elif (a := _SCENE.match(text)) and not _NOT_A_ZONE.match(a[1]):
                out.scene = a[1]
            elif a := _PASSIVE.match(text):
                net.pop(a[2], None)
                net[a[2]] = not a[1]
            elif a := _LEVEL.match(text):
                out.levels[a[1]] = int(a[3])
            elif a := _POINTS.match(text):
                out.points.append((out.scene, int(a[1])))
    out.allocated = [k for k, on in net.items() if on]
    out.refunded = [k for k, on in net.items() if not on]
    return out


def _plain(name: str) -> str:
    """Without accents or capitals: few players type them again in Exulux."""
    letters = unicodedata.normalize("NFKD", name.casefold())
    return "".join(c for c in letters if not unicodedata.combining(c)).translate(_LETTERS)


def level_of(name: str, levels: dict[str, int]) -> int | None:
    """Last level announced for this character. The exact name first: a party can have both Ada and Ádá."""
    for same in (lambda n: unicodedata.normalize("NFC", n).casefold(), _plain):
        found = {same(n): v for n, v in levels.items()}
        if same(name) in found:
            return found[same(name)]
    return None


def find() -> Path | None:
    """Game log, found from the programs installed on Windows."""
    try:
        import winreg
    except ImportError:
        return None
    for root, flag in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)):
        try:
            key = winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0, winreg.KEY_READ | flag)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(key)[0]):
            try:
                with winreg.OpenKey(key, winreg.EnumKey(key, i)) as k:
                    if winreg.QueryValueEx(k, "DisplayName")[0] == "Path of Exile 2":
                        file = Path(winreg.QueryValueEx(k, "InstallLocation")[0]) / "logs" / "Client.txt"
                        if file.is_file():
                            return file
            except OSError:
                continue
    return None
