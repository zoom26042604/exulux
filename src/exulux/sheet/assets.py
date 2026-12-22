"""Pictures, styles and shared data shown by the interface."""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from .. import paths
from ..paths import DATA, POB_SRC, VENDOR, WEB
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from . import extract
from .art import GameArt
from .centre import FIXED, Centre
from .icons import IconStore

SLOT_ICONS = ["amulet", "belt", "body_armour", "boots", "flask", "gloves", "helmet", "ring_left", "ring_right",
              "shield", "weapon", "weapon_swap", "shield_swap"]
HEADERS = {"rare": "RARE", "unique": "UNIQUE", "magic": "MAGIC", "white": "NORMAL"}  # title frames of items
FONTS = (VENDOR / "fonts", DATA / "fonts")  # Fontin, the game's font: can be used in the application, but not redistributed (see README)
# Frames of passives: taken, suggested next, and not taken
FRAMES = {"normal": "PSSkillFrameActive", "notable": "NotableFrameAllocated", "keystone": "KeystoneFrameAllocated", "socket": "JewelFrameAllocated",
          "normal-next": "PSSkillFrameHighlighted", "notable-next": "NotableFrameCanAllocate", "keystone-next": "KeystoneFrameCanAllocate",
          "socket-next": "JewelFrameCanAllocate", "normal-off": "PSSkillFrame", "notable-off": "NotableFrameUnallocated",
          "keystone-off": "KeystoneFrameUnallocated", "socket-off": "JewelFrameUnallocated"}
SPRITE = 96  # size of a passive in the sheet of dimmed icons


def _js(path: Path, name: str, data) -> None:
    path.write_text(f"window.{name}={json.dumps(data, ensure_ascii=False, separators=(',', ':'))};", encoding="utf-8")


def _dimmed_icons(assets: Path, tree: TreeIndex, data: dict) -> None:
    """One sheet with the icon of every passive not taken, as round pictures. Each passive gets its place in it."""
    sources = extract.icon_sources(tree, "skills-disabled_")
    found = {i: tree.nodes[str(i)].get("icon") for i in data["nodes"] if str(i) in tree.nodes}
    names = sorted({n for n in found.values() if n in sources})
    columns = math.ceil(math.sqrt(len(names)))
    place = {n: i for i, n in enumerate(names)}
    for i, node in data["nodes"].items():
        node.append(place.get(found.get(i), -1))
    if ready := next(paths.READY.glob("icons/tree-*.webp"), None):
        data["icons"] = {"file": ready.name, "columns": columns, "size": SPRITE}
        return
    key = hashlib.md5(json.dumps([SPRITE, [(n, sources[n][0].stat().st_size, sources[n][1]) for n in names]]).encode()).hexdigest()[:12]
    file = assets / "icons" / f"tree-{key}.webp"  # changes with the pictures: the browser can keep it
    data["icons"] = {"file": file.name, "columns": columns, "size": SPRITE}
    if file.exists():
        return
    store, sheet = IconStore(assets / "icons", sources), Image.new("RGBA", (columns * SPRITE, columns * SPRITE))
    mask = Image.new("L", (SPRITE * 4, SPRITE * 4))
    ImageDraw.Draw(mask).ellipse((0, 0, SPRITE * 4 - 1, SPRITE * 4 - 1), fill=255)
    mask = mask.resize((SPRITE, SPRITE), Image.LANCZOS)
    for name, i in place.items():
        icon = store.image(name).resize((SPRITE, SPRITE), Image.LANCZOS)
        sheet.paste(icon, (i % columns * SPRITE, i // columns * SPRITE), mask)
    sheet.save(file, quality=86)


def write_assets(assets: Path, eng: PobEngine, tree: TreeIndex) -> IconStore:
    assets.mkdir(parents=True, exist_ok=True)
    shutil.copytree(WEB / "fonts", assets / "fonts", dirs_exist_ok=True)
    for font in (f for folder in FONTS for f in folder.glob("*.ttf")):
        shutil.copy(font, assets / "fonts" / font.name.lower())
    icons = IconStore(assets / "icons", extract.icon_sources(tree))
    data = extract.passive_tree(eng)
    _dimmed_icons(assets, tree, data)
    data["centre"] = Centre(assets, icons, tree).data
    _js(assets / "tree.js", "TREE", data)
    if not paths.READY.is_dir():
        _slots_and_frames(assets, icons)
    return icons


def _slots_and_frames(assets: Path, icons: IconStore) -> None:
    for folder in ("slots", "frames"):
        (assets / folder).mkdir(exist_ok=True)
    for name, rarity in HEADERS.items():
        for side in ("left", "middle", "right"):
            shutil.copy(POB_SRC / "Assets" / f"itemsheader{name}{side}.png", assets / "slots" / f"{rarity}-{side}.png")
    for name in SLOT_ICONS:
        shutil.copy(POB_SRC / "Assets" / f"icon_{name}.png", assets / "slots" / f"{name}.png")
    for name, source in FRAMES.items():
        if (frame := icons.image(source)) is not None:  # without a picture, the tree draws a plain circle
            frame.save(assets / "frames" / f"{name}.webp", quality=90)


def write_every_picture(out: Path, eng: PobEngine, tree: TreeIndex) -> None:
    """Every picture the page can show, for the installed program (paths.READY)."""
    icons = write_assets(out, eng, tree)
    centre = Centre(out, icons, tree)
    own = [n for n, (file, _) in icons.sources.items() if file.name.startswith(("skills_", "gem-icons"))]  # the others are in the art and the centre
    for name in sorted(own, key=lambda n: str(icons.sources[n][0])):  # one texture at a time
        icons.get(name)
    for character, ascendancy in tree.ascendancies.values():
        write_art(ascendancy, character, out, icons)
        write_art("", character, out, icons)
    for name in (*FIXED, *centre.ascendancies, *(f"{a}-frames" for a in centre.ascendancies)):
        centre.picture(name)
    (out / "tree.js").unlink()  # written at each start
    shutil.rmtree(out / "fonts")


def write_art(ascendancy: str, character: str, assets: Path, icons: IconStore) -> str | None:
    """Artwork of the ascendancy (or else of the class). It takes 0.3 s to write, so only once for each version of the picture."""
    for name in (ascendancy, character):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower())
        if name and (ready := next(paths.READY.glob(f"art/{slug}-??????.webp"), None)):
            return ready.name
        if source := icons.sources.get(f"Classes{name}"):
            version = hashlib.md5(json.dumps([source[0].stat().st_size, source[1]]).encode()).hexdigest()[:6]
            file = assets / "art" / f"{slug}-{version}.webp"
            if not file.exists():
                file.parent.mkdir(exist_ok=True)
                icons.image(f"Classes{name}").resize((1100, 1100), Image.LANCZOS).save(file, quality=86)
            return file.name
    return None


def add_pictures(data: dict, icons: IconStore, pictures: GameArt) -> None:
    """Adds their pictures to passives, items and their runes."""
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
