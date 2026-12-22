"""Reads the Skills panel of the game in a screenshot: names and levels as text, support gems by their icon.

Distances are those of the panel at 1080 pixels high. The scale comes from the gap between a name and its "Level" label, so a cropped
picture or another resolution works too. The game draws some icons a little differently from its own files: each support comes with several
possible answers, and the player has the last word.
"""
from __future__ import annotations

import base64
import io
import math
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from statistics import median

from PIL import Image

from .screenshot import Line, open_picture, scan

LABEL, FIRST, STEP, DROP, RING = 188, 46, 80, 62, 18.5  # from a name: its level label, first socket, next socket, height of sockets; ring radius
SOCKETS = 5
SIDE = 11  # icons are compared as small squares of this size
DISC = [(x, y) for y in range(SIDE) for x in range(SIDE) if (x - SIDE // 2) ** 2 + (y - SIDE // 2) ** 2 <= (SIDE * .45) ** 2]
LIKELY, CLEAR = .75, .05  # score, and lead over the next icon, from which an answer is trusted
ZOOMS = (1, .9, .8)

Print = tuple[list[float], list[float]]


def _unit(values: list[float]) -> list[float]:
    size = math.sqrt(math.sumprod(values, values)) or 1
    return [v / size for v in values]


def fingerprint(icon: Image.Image) -> Print:
    """Shapes, colour by colour, then shapes and colours together. Brightness counts for little: the game lightens the icons."""
    pixels = icon.resize((SIDE, SIDE), Image.BOX).load()
    channels = [[math.sqrt(pixels[p][c] / 255) for p in DISC] for c in range(3)]
    everything = [v for c in channels for v in c]
    mean = sum(everything) / len(everything)
    return _unit([v - sum(c) / len(c) for c in channels for v in c]), _unit([v - mean for v in everything])


def alike(a: Print, b: Print) -> float:
    return (math.sumprod(a[0], b[0]) + math.sumprod(a[1], b[1])) / 2


def prints_of(file: Path) -> list[Print]:
    """An icon of the game files, at several zooms."""
    with Image.open(file) as source:
        icon = Image.new("RGBA", source.size, (0, 0, 0, 255))
        icon.alpha_composite(source.convert("RGBA"))
    icon, half = icon.convert("RGB"), source.width / 2
    return [fingerprint(icon.transform((SIDE * 3, SIDE * 3), Image.EXTENT, (half - half * z, half - half * z, half + half * z, half + half * z),
                                       Image.BILINEAR)) for z in ZOOMS]


def _squash(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub("[^a-z]", "", plain.lower())


def _named(text: str, names: dict[str, str]) -> str | None:
    key = _squash(text)
    if key in names:
        return names[key]
    if len(key) < 4:
        return None
    score, best = max(((SequenceMatcher(None, key, n).ratio(), n) for n in names if abs(len(n) - len(key)) < 4), default=(0, ""))
    return names[best] if score > .8 else None


def _split(lines: list[Line]) -> list[Line]:
    """Cuts "Entangle Level: 17" in two."""
    out = []
    for line in lines:
        at = next((i for i, w in enumerate(line.words) if i and _squash(w.text).startswith("lev")), None)
        out += [line] if at is None else [Line(line.words[:at]), Line(line.words[at:])]
    return out


RIM = [(math.cos(a), math.sin(a)) for a in (i * math.tau / 40 for i in range(40))]


def _gold(picture: Image.Image, x: float, y: float, scale: float) -> list[float]:
    """How golden the ring is, point by point, if its middle is here."""
    out = []
    for cos, sin in RIM:
        px, py = round(x + cos * RING * scale), round(y + sin * RING * scale)
        red, _, blue = picture.getpixel((px, py)) if 0 <= px < picture.width and 0 <= py < picture.height else (0, 0, 0)
        out.append(min(max(red - blue, 0) / 60, 1) if red > 80 else 0)
    return out


def _socket(picture: Image.Image, x: float, y: float, scale: float) -> tuple[float, float, bool] | None:
    """Exact middle of a socket near a place, and whether its lower part is missing. None without an open socket."""
    places = [(x + dx * scale, y + dy * scale) for dx in range(-5, 6) for dy in range(-5, 6)]
    rings = [(_gold(picture, *place, scale), place) for place in places]
    ring, (x, y) = max(rings, key=lambda r: sum(r[0]))
    above, below = (sum(v for v, (_, sin) in zip(ring, RIM) if (sin < 0) == up) / (len(RIM) / 2) for up in (True, False))
    return (x, y, below < .4) if above > .5 else None


def _level(picture: Image.Image, x: float, y: float, scale: float) -> tuple[int | None, bool]:
    """Level of a skill, and whether the game shows it in blue: then it includes bonuses from items and passives."""
    box = [round(v) for v in (x + LABEL * scale - 4, y - 13 * scale, x + 268 * scale, y + 15 * scale)]
    votes = Counter()
    for zoom in (4, 6, 8):
        for invert in (True, False):
            text = "".join(line.text for line in scan(picture.crop(box), invert, zoom)).replace(" ", "")
            if (m := re.search(r"(\d{1,2})\D*$", text)) and 1 <= int(m[1]) <= 40:
                votes[int(m[1])] += 1
    # A digit is sometimes missed, never invented: the longest number wins, then the most frequent
    number = max(votes, key=lambda n: (n > 9, votes[n]), default=None)
    digits = picture.crop((round(x + 234 * scale), box[1], box[2], box[3]))
    bright = [p for p in digits.get_flattened_data() if max(p) > 130]
    return number, bool(bright) and sum(b - r for r, _, b in bright) / len(bright) > 25


def read(data: bytes, skills: set[str]) -> list[dict]:
    """[{"name", "level", "boosted", "cut", "icons": [picture of each filled socket]}]. Empty if this is not the Skills panel."""
    picture, names = open_picture(data).convert("RGB"), {_squash(n): n for n in skills}
    found: dict[str, tuple[float, float]] = {}  # left side and middle of each name
    gaps: list[float] = []

    def look(area: Image.Image, left: float, zoom: float) -> None:
        for invert in (True, False):
            lines = _split(scan(area, invert, zoom))
            labels = [x for x in lines if _squash(x.text).startswith("lev")]
            for line in lines:
                near = [x for x in labels if abs(x.y - line.y) < max(line.height, 12) and x.x > line.x]
                if near and (name := _named(line.text, names)) and name not in found:
                    found[name] = line.x + left, line.y
                    gaps.append((min(x.x for x in near) - line.x) / LABEL)
    look(picture, 0, 3)
    if not found:
        return []
    left, scale = median(x for x, _ in found.values()), median(gaps)
    edges = max(0, round(left - 12 * scale)), min(picture.width, round(left + 270 * scale))
    for zoom in (2, 3):  # again, closer: only the names and levels
        look(picture.crop((edges[0], 0, edges[1], picture.height)), edges[0], zoom)
    scale, out = median(gaps), []
    for name, (left, middle) in sorted(found.items(), key=lambda i: i[1][1]):
        y, icons, cut = middle + DROP * scale, [], False
        for i in range(SOCKETS):
            socket = _socket(picture, left + (FIRST + STEP * i) * scale, y, scale)
            if not socket:
                cut = cut or not i  # not even an empty one: the edge of the panel hides them, so nothing is known
                break
            x, at, short = socket
            cut, r = cut or short, round(22 * scale)
            icon = picture.crop((round(x) - r, round(at) - r, round(x) + r, round(at) + r))
            if not cut and _filled(icon):
                icons.append(icon)
        level, boosted = _level(picture, left, middle, scale)
        out.append({"name": name, "level": level, "boosted": boosted, "cut": cut, "icons": icons})
    return out


def _filled(icon: Image.Image) -> bool:
    edge = round(icon.width * .3)
    middle = icon.crop((edge, edge, icon.width - edge, icon.width - edge)).resize((6, 6), Image.BOX)
    return max(max(p) for p in middle.get_flattened_data()) > 60


def prints_seen(icon: Image.Image) -> list[Print]:
    """A socket of a screenshot, slightly moved and zoomed: the exact place is not known to the pixel."""
    middle, scale, out = icon.width / 2, icon.width / 44, []
    for r in (14, 15, 16, 17):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                a, b, h = middle + dx * scale, middle + dy * scale, r * scale
                out.append(fingerprint(icon.transform((SIDE * 3, SIDE * 3), Image.EXTENT, (a - h, b - h, a + h, b + h), Image.BILINEAR)))
    return out


def taught(icon: Image.Image) -> Print:
    """What to remember of a socket the player named."""
    middle, half = icon.width / 2, icon.width * 15.5 / 44
    place = (middle - half, middle - half, middle + half, middle + half)
    return tuple([round(v, 4) for v in part] for part in fingerprint(icon.transform((SIDE * 3, SIDE * 3), Image.EXTENT, place, Image.BILINEAR)))


def rank(icon: Image.Image, known: dict[str, list[Print]]) -> list[tuple[float, str]]:
    """Names of `known`, closest first."""
    seen = prints_seen(icon)
    return sorted(((max(alike(a, b) for a in seen for b in prints), name) for name, prints in known.items()), reverse=True)


def as_text(icon: Image.Image) -> str:
    out = io.BytesIO()
    icon.resize((66, 66), Image.LANCZOS).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()
