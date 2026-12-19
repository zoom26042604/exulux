"""Images, styles et données communes que l'interface affiche."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from PIL import Image

from ..paths import DATA, POB_SRC, VENDOR, WEB
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from . import extract
from .art import GameArt
from .icons import IconStore

SLOT_ICONS = ["amulet", "belt", "body_armour", "boots", "flask", "gloves", "helmet", "ring_left", "ring_right",
              "shield", "weapon", "weapon_swap", "shield_swap"]
HEADERS = {"rare": "RARE", "unique": "UNIQUE", "magic": "MAGIC", "white": "NORMAL"}  # cadres de titre des objets
FONTS = (VENDOR / "fonts", DATA / "fonts")  # Fontin, la police du jeu : utilisable dans l'application, mais pas redistribuable (cf. README)
FRAMES = {"normal": "PSSkillFrameActive", "notable": "NotableFrameAllocated", "keystone": "KeystoneFrameAllocated",
          "socket": "JewelFrameAllocated"}


def _js(path: Path, name: str, data) -> None:
    path.write_text(f"window.{name}={json.dumps(data, ensure_ascii=False, separators=(',', ':'))};", encoding="utf-8")


def write_assets(assets: Path, eng: PobEngine, tree: TreeIndex) -> IconStore:
    assets.mkdir(parents=True, exist_ok=True)
    shutil.copytree(WEB / "fonts", assets / "fonts", dirs_exist_ok=True)
    for font in (f for folder in FONTS for f in folder.glob("*.ttf")):
        shutil.copy(font, assets / "fonts" / font.name.lower())
    (assets / "slots").mkdir(exist_ok=True)
    for name, rarity in HEADERS.items():
        for side in ("left", "middle", "right"):
            shutil.copy(POB_SRC / "Assets" / f"itemsheader{name}{side}.png", assets / "slots" / f"{rarity}-{side}.png")
    for name in SLOT_ICONS:
        shutil.copy(POB_SRC / "Assets" / f"icon_{name}.png", assets / "slots" / f"{name}.png")
    _js(assets / "tree.js", "TREE", extract.passive_tree(eng))
    icons = IconStore(assets / "icons", extract.icon_sources(tree))
    (assets / "frames").mkdir(exist_ok=True)
    for name, source in FRAMES.items():
        if (frame := icons.image(source)) is not None:  # sans image, l'arbre dessine un simple cercle
            frame.save(assets / "frames" / f"{name}.webp", quality=90)
    return icons


def write_art(ascendancy: str, character: str, assets: Path, icons: IconStore) -> str | None:
    """Illustration de l'ascendance (à défaut, de la classe)."""
    for name in (ascendancy, character):
        if (art := icons.image(f"Classes{name}")) is not None:
            file = re.sub(r"\W+", "-", name.lower()) + ".webp"
            (assets / "art").mkdir(exist_ok=True)
            art.resize((1100, 1100), Image.LANCZOS).save(assets / "art" / file, quality=86)
            return file
    return None


def add_pictures(data: dict, icons: IconStore, pictures: GameArt) -> None:
    """Ajoute leurs images aux passifs, aux objets et à leurs runes."""
    for n in data["nodes"]:
        n["icon"] = icons.get(n.get("icon"))
    for i in data["items"]:
        unique = i["rarity"] == "UNIQUE"
        i["art"] = pictures.get("unique", i["name"].split(", ")[0]) if unique else pictures.get("base", i["base"])
        if i.get("sockets"):
            i["sockets"]["art"] = {n: pictures.get("base", n) for n in i["sockets"]["runes"] if n != "None"}


def gem_cards(eng: PobEngine, names: set[str], icons: IconStore, pictures: GameArt) -> dict[str, dict]:
    gems = {}
    for name in sorted(names):
        if info := extract.gem(eng, name):
            art = pictures.get("support", name) if info["support"] else None
            gems[name] = info | {"icon": icons.get(info.get("icon")), "art": art}
    return gems
