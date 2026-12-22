"""What the game draws on the passive tree besides the passives: the ring, the artwork and frames of each ascendancy, the campaign rewards,
and the coloured art behind each group of passives.

Each picture is drawn the first time the page asks for it: all of them take 15 seconds.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from pathlib import Path

from PIL import Image

from ..paths import POB_SRC
from ..pob.tree import TreeIndex
from . import icons as textures
from .icons import IconStore, delivered

FRAME, REWARD, COLUMNS = 216, 188, 6  # cells of the sheets, in pixels
ART, ART_COLUMNS = 256, 9  # the art behind the groups
NUMBERS = 3  # the most options a reward has
STATES = ("Allocated", "CanAllocate", "Normal")  # columns of the frames: taken, suggested next, and not taken. Rows: notable, small
FIXED = ("ring", "ring-lit", "start", "rewards", "numbers", "clusters")  # pictures that do not depend on the ascendancy
RING = {"ring": "BGTree", "ring-lit": "BGTreeActive"}  # the lit part points up: the page turns it towards the start of the class
REWARD_BACK = "art/textures/interface/2d/2dart/uiimages/ingame/passivetree/bonusbg.dds"
LAST_ACT = 6  # rewards of the interludes have no act in the name of their picture


def _slug(name: str) -> str:
    return re.sub(r"\W+", "-", name.lower())


def _lines(mods: list[str]) -> tuple[str, ...]:
    """The tree says "Armour" and the campaign "Global Armour"; the order of the lines differs too."""
    return tuple(sorted(re.sub(r"\bGlobal ", "", m) for m in mods))


def _centred(sheet: Image.Image, im: Image.Image, column: int, row: int, cell: int) -> None:
    sheet.alpha_composite(im, (column * cell + (cell - im.width) // 2, row * cell + (cell - im.height) // 2))


class Centre:
    """`data` says where the pictures go. `discs` {ascendancy: [x, y, picture]} is the middle of its artwork in the tree,
    `rewards` {passive: [place in the sheet, act]}. `<picture>-frames` has the frames of its passives.
    `clusters` [[x, y, place in the art sheet]]."""

    def __init__(self, assets: Path, icons: IconStore, tree: TreeIndex):
        file = POB_SRC / "TreeData" / tree.version / "tree.json"
        text = file.read_bytes()
        raw = json.loads(text)
        self.assets, self.icons, self._drawing = assets, icons, threading.Lock()
        self.ascendancies = {_slug(a["name"]): a for c in raw["classes"] for a in c.get("ascendancies", []) if a["background"]["image"] in icons.sources}
        self.rewards = sorted((i, n) for i, n in raw["nodes"].items() if n.get("isQuestReward"))
        self.folder = assets / "centre" / hashlib.md5(text).hexdigest()[:12]  # changes with the pictures: the browser can keep them
        act = {i: re.search(r"/a(\d)\w*\.dds$", n["icon"]) for i, n in self.rewards}
        groups = raw["groups"] if isinstance(raw["groups"], dict) else {str(k): g for k, g in enumerate(raw["groups"], 1)}
        behind = [n for n in raw["nodes"].values() if n.get("isOnlyImage") and n.get("activeEffectImage") in icons.sources and not n["orbit"]]
        self.art = sorted({n["activeEffectImage"] for n in behind})
        place = {name: k for k, name in enumerate(self.art)}
        clusters = [[round(g["x"]), round(g["y"]), place[n["activeEffectImage"]]] for n in behind if (g := groups.get(str(n["group"])))]
        self.data = {
            "folder": self.folder.relative_to(assets).as_posix(),
            "discs": {a["name"]: [round(a["background"]["x"], 1), round(a["background"]["y"], 1), s] for s, a in self.ascendancies.items()},
            "rewards": {i: [k, int(act[i][1]) if act[i] else LAST_ACT] for k, (i, _) in enumerate(self.rewards)},
            "sheet": {"columns": COLUMNS, "size": REWARD},
            "clusters": clusters,
            "art": {"columns": ART_COLUMNS, "size": ART, "count": len(self.art)},
        }

    def place(self, rewards: list[dict]) -> None:
        """Adds to each campaign reward its passive (`node`) and, with options, the place of each one on the tree (`order`)."""
        for r in rewards:
            options, mods = [_lines(o) for o in r.get("options", [])], _lines(r.get("mods", []))
            for i, n in self.rewards:
                offered = [_lines(o["stats"]) for o in n.get("options", [])]
                if options and sorted(options) == sorted(offered):
                    r["node"], r["order"] = int(i), [offered.index(o) for o in options]
                elif mods and not offered and mods == _lines(n["stats"]) and self.data["rewards"][i][1] == r["act"]:
                    r["node"] = int(i)

    def picture(self, name: str) -> Path | None:
        """File of a picture: ring, ring-lit, start, rewards, numbers, clusters, an ascendancy, or the frames of one."""
        file = delivered(self.assets, f"{self.data['folder']}/{name}.webp")
        with self._drawing:
            if not file.exists():
                try:
                    im = self._draw(name)
                finally:
                    textures.release()
                if im is None:
                    return None
                self.folder.mkdir(parents=True, exist_ok=True)
                part = file.with_suffix(".part")  # a program closed meanwhile leaves no half picture
                im.save(part, "WEBP", quality=88)
                part.replace(file)
        return file

    def _draw(self, name: str) -> Image.Image | None:
        if name in RING:
            return self.icons.image(RING[name]).resize((2000, 2000), Image.LANCZOS)
        if name == "start":
            return self.icons.image("AscendancyMiddle")
        if name == "rewards":
            sheet = Image.new("RGBA", (REWARD * COLUMNS, REWARD * -(-len(self.rewards) // COLUMNS)))
            for i, (_, n) in enumerate(self.rewards):
                for part in (REWARD_BACK, n["nodeOverlay"]["alloc"], n["icon"]):
                    if (im := self.icons.image(part)) is not None:
                        _centred(sheet, im, i % COLUMNS, i // COLUMNS, REWARD)
            return sheet
        if name == "numbers":
            sheet = Image.new("RGBA", (REWARD * NUMBERS, REWARD))
            for k in range(NUMBERS):
                if (im := self.icons.image(f"GoldenNumber{k + 1}")) is not None:
                    _centred(sheet, im, k, 0, REWARD)
            return sheet
        if name == "clusters":
            sheet = Image.new("RGBA", (ART * ART_COLUMNS, ART * -(-len(self.art) // ART_COLUMNS)))
            for k, source in enumerate(self.art):
                if (im := self.icons.image(source)) is not None:
                    sheet.paste(im.resize((ART, ART), Image.LANCZOS), (k % ART_COLUMNS * ART, k // ART_COLUMNS * ART))
            return sheet
        if a := self.ascendancies.get(name):
            return self.icons.image(a["background"]["image"])
        if a := self.ascendancies.get(name.removesuffix("-frames")):
            sheet = Image.new("RGBA", (FRAME * len(STATES), FRAME * 2))
            for row, size in enumerate(("Large", "Small")):
                for column, state in enumerate(STATES):
                    if (im := self.icons.image(f"{a['name']}Frame{size}{state}")) is not None:
                        _centred(sheet, im, column, row, FRAME)
            return sheet
        return None
