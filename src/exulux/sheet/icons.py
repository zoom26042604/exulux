"""Extracts the game icons provided by PoB (DDS texture arrays compressed with zstd)."""
from __future__ import annotations

import hashlib
import io
import struct
from functools import lru_cache
from pathlib import Path

import zstandard
from PIL import Image

from .. import paths

HEADER = 148  # DDS header (128 bytes) + DX10 extension (20 bytes)
_BLOCK_BYTES = {71: 8, 72: 8, 98: 16, 99: 16}  # BC1 and BC7: bytes per block of 4x4 pixels


@lru_cache(maxsize=16)
def _read(path: Path) -> bytes:
    with path.open("rb") as f:
        return zstandard.ZstdDecompressor().stream_reader(f).read()


def release() -> None:
    """Forgets the decompressed textures: the icons already written are files."""
    _read.cache_clear()


def _level_size(fmt: int, w: int, h: int) -> int:
    if fmt in _BLOCK_BYTES:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * _BLOCK_BYTES[fmt]
    if fmt in (28, 29):  # RGBA 8 bits
        return w * h * 4
    raise ValueError(f"DXGI format not supported: {fmt}")


def layer(path: Path, index: int) -> Image.Image:
    """Picture number `index` (from 1, as in PoB) of a texture array."""
    d = _read(path)
    h, w = struct.unpack_from("<II", d, 12)
    mips = max(1, struct.unpack_from("<I", d, 28)[0])
    fmt, count = struct.unpack_from("<I", d, 128)[0], struct.unpack_from("<I", d, 140)[0]
    if not 1 <= index <= count:
        raise IndexError(f"{path.name}: picture {index} is out of 1..{count}")
    stride = sum(_level_size(fmt, max(1, w >> m), max(1, h >> m)) for m in range(mips))
    first = _level_size(fmt, w, h)
    if fmt in (28, 29):
        start = HEADER + (index - 1) * stride
        return Image.frombytes("RGBA", (w, h), d[start:start + first])
    head = bytearray(d[:HEADER])
    struct.pack_into("<I", head, 28, 1)  # a single mipmap level
    struct.pack_into("<I", head, 140, 1)  # a single picture
    start = HEADER + (index - 1) * stride
    return Image.open(io.BytesIO(bytes(head) + d[start:start + first])).convert("RGBA")


def delivered(assets: Path, name: str) -> Path:
    """Where a picture is: delivered with the program, or else its place in `assets`, where it is written the first time."""
    ready = paths.READY / name
    return ready if ready.is_file() else assets / name


class IconStore:
    """Writes each requested icon once and returns its file name."""

    def __init__(self, out: Path, sources: dict[str, tuple[Path, int | list[int]]]):
        self.out, self.sources = out, sources
        self.names: dict[str, str] = {}
        out.mkdir(parents=True, exist_ok=True)

    def image(self, name: str) -> Image.Image | None:
        """Original picture. A source is a picture number, or [x, y, width, height, number]."""
        if name not in self.sources:
            return None
        path, where = self.sources[name]
        if not path.is_file():  # installed program: only what the page shows is there, already made
            return None
        if isinstance(where, int):
            return layer(path, where)
        x, y, w, h, index = where
        return layer(path, index).crop((x, y, x + w, y + h))

    def get(self, icon: str | None) -> str | None:
        if not icon or icon not in self.sources:
            return None
        if icon not in self.names:
            name = hashlib.md5(icon.encode()).hexdigest()[:12] + ".webp"  # stable: the browser can keep it
            if not delivered(self.out.parent, f"{self.out.name}/{name}").exists():
                if (im := self.image(icon)) is None:
                    return None
                im.save(self.out / name, quality=88)
            self.names[icon] = name
        return self.names[icon]
