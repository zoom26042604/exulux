"""Reads a screenshot the player gives: an item, or gem names. The picture stays on this computer.

Windows recognises the text. Each line is then matched with the wordings Path of Building knows, so a letter read wrong
does not matter. Numbers cannot be checked that way: the player confirms the result before it is used.
"""
from __future__ import annotations

import asyncio
import io
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher

from PIL import Image, ImageOps

NUMBER = r"\d+(?:\.\d+)?"
RANGE = re.compile(rf"\((-?{NUMBER})-(-?{NUMBER})\)")
WIDTH = 2600  # longest side Windows accepts


TRIES = (True, False)  # dark text on light ground is read best, but not always


@dataclass
class Word:
    x: float
    y: float
    width: float
    height: float
    text: str


@dataclass
class Line:
    """Words read on one line. `x`: left side, `y`: middle, in pixels of the picture."""
    words: list[Word]

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def x(self) -> float:
        return min(w.x for w in self.words)

    @property
    def height(self) -> float:
        return max(w.height for w in self.words)

    @property
    def y(self) -> float:
        return (min(w.y for w in self.words) + max(w.y + w.height for w in self.words)) / 2


def open_picture(data: bytes) -> Image.Image:
    try:
        picture = Image.open(io.BytesIO(data))
        picture.load()
        return picture
    except (OSError, Image.DecompressionBombError):
        raise ValueError("This picture cannot be read.") from None


def scan(picture: Image.Image, invert: bool = True, zoom: float = 3) -> list[Line]:
    """Lines of text of a picture, from top to bottom."""
    if sys.platform != "win32":
        raise ValueError("Reading screenshots needs Windows.")
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    scale = min(WIDTH / max(picture.size), zoom)  # small text is read better once enlarged
    picture = picture.convert("L").resize([max(40, round(v * scale)) for v in picture.size], Image.LANCZOS)
    picture = ImageOps.autocontrast(picture, cutoff=1)
    picture = (ImageOps.invert(picture) if invert else picture).convert("RGBA")
    engine = OcrEngine.try_create_from_language(Language("en-US")) or OcrEngine.try_create_from_user_profile_languages()
    if not engine:
        raise ValueError("Windows has no text recognition installed. Add English in the language settings of Windows.")
    writer = DataWriter()
    writer.write_bytes(picture.tobytes("raw", "BGRA"))
    bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8, *picture.size)

    async def recognise():
        return await engine.recognize_async(bitmap)
    lines = []
    for line in asyncio.run(recognise()).lines:
        boxes = [(w.bounding_rect, w.text) for w in line.words]
        lines.append(Line([Word(b.x / scale, b.y / scale, b.width / scale, b.height / scale, t) for b, t in boxes]))
    return sorted(lines, key=lambda x: (min(w.y for w in x.words), x.x))


def read_text(data: bytes, invert: bool = True) -> list[str]:
    return [line.text for line in scan(open_picture(data), invert)]


def _shape(text: str) -> str:
    """Wording of a line, without its numbers."""
    text = RANGE.sub("#", text)
    return re.sub(r"\s+", " ", re.sub(NUMBER, "#", text)).strip().lower()


def _digits(text: str) -> str:
    """Letters often read in place of digits, next to a digit or a sign."""
    fixed = re.sub(r"(?<=[+\-\d(.])[lI|](?=[\d%\s.)]|$)", "1", text)
    return re.sub(r"(?<=[+\-\d(.])[oO](?=[\d%\s.)]|$)", "0", fixed)


class Wordings:
    """Finds the closest known text."""

    def __init__(self, texts):
        self.by_shape: dict[str, list[str]] = defaultdict(list)
        self.by_word: dict[str, set[str]] = defaultdict(set)
        for t in texts:
            shape = _shape(t)
            self.by_shape[shape].append(t)
            for w in re.findall(r"[a-z]{3,}", shape):
                self.by_word[w[:4]].add(shape)

    def closest(self, text: str, least: float) -> tuple[float, str] | None:
        shape = _shape(text)
        if not re.search("[a-z]{3}", shape):
            return None
        if shape in self.by_shape:
            return 1.0, shape
        shared: dict[str, int] = defaultdict(int)
        for w in set(re.findall(r"[a-z]{3,}", shape)):
            for s in self.by_word.get(w[:4], ()):
                shared[s] += 1
        best = None
        for s in sorted(shared, key=lambda s: (-shared[s], abs(len(s) - len(shape))))[:40]:
            score = SequenceMatcher(None, shape, s, autojunk=False).ratio()
            if score >= least and (not best or score > best[0]):
                best = score, s
        return best


def _fill(known: str, numbers: list[str]) -> str:
    """A known wording with the numbers that were read."""
    values = iter(numbers)
    return re.sub(rf"{RANGE.pattern}|{NUMBER}", lambda m: next(values, m[0]), known)


def _fits(known: str, numbers: list[str]) -> bool:
    """True if every number is possible for this line."""
    places = list(re.finditer(rf"{RANGE.pattern}|{NUMBER}", known))
    if len(places) != len(numbers):
        return False
    for place, n in zip(places, numbers):
        low, high = (sorted(map(abs, map(float, place.groups()))) if place[1] else (float(place[0]),) * 2)
        if not low <= float(n) <= high:
            return False
    return True


def read_item(lines: list[str], uniques: list[dict], bases: list[str], mods: Wordings) -> dict | None:
    """{"text": item as the game would copy it, "doubt": [lines to check]}, or None without a known item."""
    lines = [_digits(x.strip()) for x in lines if x.strip()]
    unique, at = _unique(lines, uniques)
    base = unique["base"] if unique else None
    if not base:
        known = sorted(bases, key=len, reverse=True)
        for i, x in enumerate(lines):
            base = next((b for b in known if re.search(rf"\b{re.escape(b)}\b", x, re.IGNORECASE)), None)
            if not base and 5 <= len(x) <= 40:
                base = max(((SequenceMatcher(None, x.lower(), b.lower()).ratio(), b) for b in known if abs(len(b) - len(x)) < 3), default=(0, ""))
                base = base[1] if base[0] > .88 else None
            if base:
                at = i
                break
    if not base:
        return None
    own = Wordings(unique["lines"]) if unique else None
    rows, doubt, i = [], [], at + 1
    while i < len(lines):
        best = None
        for n in (1, 2, 3):  # a long modifier takes several lines
            text = " ".join(lines[i:i + n])
            found = (own or mods).closest(text, .82 if own else .86)
            if found and i + n <= len(lines) and (not best or found[0] > best[0] + .01):
                best = (*found, n, text)
        if not best:
            i += 1
            continue
        score, shape, n, text = best
        numbers = re.findall(NUMBER, RANGE.sub("", text) if RANGE.search(text) and len(re.findall(NUMBER, RANGE.sub("", text))) else text)
        options = (own or mods).by_shape[shape]
        fit = next((o for o in options if _fits(o, numbers)), None)
        row = _fill(fit or options[0], numbers)
        rows.append((shape, row))
        if not fit:
            doubt.append(row)
        i += n
    if unique:  # its modifiers never change: the ones that were not read keep average values
        read, texts = dict(rows), []
        for x in unique["lines"]:
            texts.append(read.get(_shape(x)) or _average(x))
            if _shape(x) not in read:
                doubt.append(texts[-1])
        head = ["Rarity: UNIQUE", unique["name"], base]
    else:
        texts = [r for _, r in rows]
        head = ["Rarity: RARE", lines[at - 1].title().replace("'S", "'s") if at and re.fullmatch(r"[A-Za-z' ]{4,30}", lines[at - 1]) else "Read Item", base]
    return {"text": "\n".join(head + texts), "doubt": doubt, "found": len(rows)}


def _average(line: str) -> str:
    def middle(m):
        low, high = float(m[1]), float(m[2])
        value = (low + high) / 2
        return f"{value:.2f}".rstrip("0").rstrip(".") if "." in m[0] else str(round(value))
    return RANGE.sub(middle, line)


def _unique(lines: list[str], uniques: list[dict]) -> tuple[dict | None, int]:
    for i, x in enumerate(lines):
        for u in uniques:
            name = u["name"].lower()
            if abs(len(name) - len(x)) < 4 and SequenceMatcher(None, name, x.lower()).ratio() > .87:
                near = " ".join(lines[i + 1:i + 3]).lower()
                if SequenceMatcher(None, u["base"].lower(), near[:len(u["base"]) + 2]).ratio() > .7 or u["base"].lower() in near:
                    return u, i + 1
    return None, 0


def read_gems(lines: list[str], skills: set[str], supports: set[str]) -> list[dict]:
    """Gem names in reading order: each skill with the supports that follow it."""
    names = {n.lower(): n for n in supports | skills}
    out: list[dict] = []
    for x in lines:
        text = re.sub(r"\s*\(?\b(?:level|lv\.?)\s*\d+.*$", "", x, flags=re.IGNORECASE).strip().lower()
        name = names.get(text)
        if not name and len(text) >= 5:
            score, close = max((SequenceMatcher(None, text, n).ratio(), n) for n in names if abs(len(n) - len(text)) < 3) if any(
                abs(len(n) - len(text)) < 3 for n in names) else (0, "")
            name = names[close] if score > .88 else None
        if not name:
            continue
        if name in skills:
            if name not in [s["name"] for s in out]:
                out.append({"name": name, "supports": []})
        elif out and name not in out[-1]["supports"]:
            out[-1]["supports"].append(name)
    return out
