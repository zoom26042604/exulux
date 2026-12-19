"""Lecture du journal du jeu (Client.txt) : zone, niveau, passifs et points de quête.

On ne garde que ces lignes. Le chat est ignoré : ses lignes ont un préfixe (#, %, @, $, &) ou le nom du joueur
avant les deux-points, alors que les messages du jeu commencent par « : ».
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_LINE = re.compile(r"^\S+ \S+ \d+ [0-9a-f]+ \[(?:INFO|DEBUG) Client \d+\] (.*)$")
_AREA = re.compile(r'Generating level (\d+) area "([^"]+)"')
_SCENE = re.compile(r"\[SCENE\] Set Source \[(.+)\]$")
_PASSIVE = re.compile(r"Successfully (un)?allocated passive skill id: ([^\s,]+), name: ")
_LEVEL = re.compile(r": (\S+) \(([^)]+)\) is now level (\d+)$")
_POINTS = re.compile(r": You have received (\d+) Passive Skill Points?\.$")
_NOT_A_ZONE = re.compile(r"^(\(null\)|\(unknown\)|Act \d+)$")


@dataclass
class Changes:
    end: int = 0  # position de lecture suivante
    scene: str | None = None
    scene_level: int | None = None
    levels: dict[str, int] = field(default_factory=dict)  # dernier niveau annoncé par nom (groupe compris)
    allocated: list[str] = field(default_factory=list)
    refunded: list[str] = field(default_factory=list)
    points: list[tuple[str | None, int]] = field(default_factory=list)  # (zone, nombre)


def read(file: Path, start: int = 0, stop: int | None = None) -> Changes:
    """Résumé des lignes complètes écrites depuis `start`, et avant `stop`."""
    size = file.stat().st_size
    out = Changes(end=start if start <= size else 0)  # journal remis à zéro par le jeu
    net: dict[str, bool] = {}
    with file.open("rb") as f:
        f.seek(out.end)
        for raw in f:
            if not raw.endswith(b"\n") or stop is not None and out.end >= stop:
                break  # ligne en cours d'écriture, ou limite atteinte
            out.end += len(raw)
            m = _LINE.match(raw.decode("utf-8", "replace").rstrip())
            if not m:
                continue
            text = m[1]
            if a := _AREA.match(text):
                out.scene_level = int(a[1])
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


def find() -> Path | None:
    """Journal du jeu, d'après les programmes installés de Windows."""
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
