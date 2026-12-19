"""Extraction des icônes du jeu fournies par PoB (tableaux de textures DDS compressés en zstd)."""
from __future__ import annotations

import hashlib
import io
import struct
from functools import lru_cache
from pathlib import Path

import zstandard
from PIL import Image

HEADER = 148  # en-tête DDS (128 octets) + extension DX10 (20 octets)
_BLOCK_BYTES = {71: 8, 72: 8, 98: 16, 99: 16}  # BC1 et BC7 : octets par bloc de 4x4 pixels


@lru_cache(maxsize=16)
def _read(path: Path) -> bytes:
    with path.open("rb") as f:
        return zstandard.ZstdDecompressor().stream_reader(f).read()


def _level_size(fmt: int, w: int, h: int) -> int:
    if fmt in _BLOCK_BYTES:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * _BLOCK_BYTES[fmt]
    if fmt in (28, 29):  # RGBA 8 bits
        return w * h * 4
    raise ValueError(f"Format DXGI non géré : {fmt}")


def layer(path: Path, index: int) -> Image.Image:
    """Image n° `index` (à partir de 1, comme dans PoB) d'un tableau de textures."""
    d = _read(path)
    h, w = struct.unpack_from("<II", d, 12)
    mips = max(1, struct.unpack_from("<I", d, 28)[0])
    fmt, count = struct.unpack_from("<I", d, 128)[0], struct.unpack_from("<I", d, 140)[0]
    if not 1 <= index <= count:
        raise IndexError(f"{path.name} : image {index} hors de 1..{count}")
    stride = sum(_level_size(fmt, max(1, w >> m), max(1, h >> m)) for m in range(mips))
    first = _level_size(fmt, w, h)
    if fmt in (28, 29):
        start = HEADER + (index - 1) * stride
        return Image.frombytes("RGBA", (w, h), d[start:start + first])
    head = bytearray(d[:HEADER])
    struct.pack_into("<I", head, 28, 1)  # un seul niveau de détail
    struct.pack_into("<I", head, 140, 1)  # une seule image
    start = HEADER + (index - 1) * stride
    return Image.open(io.BytesIO(bytes(head) + d[start:start + first])).convert("RGBA")


class IconStore:
    """Écrit chaque icône demandée une seule fois et renvoie son nom de fichier."""

    def __init__(self, out: Path, sources: dict[str, tuple[Path, int | list[int]]]):
        self.out, self.sources = out, sources
        self.names: dict[str, str] = {}
        out.mkdir(parents=True, exist_ok=True)

    def image(self, name: str) -> Image.Image | None:
        """Image d'origine. Une source est un n° d'image, ou [x, y, largeur, hauteur, n°]."""
        if name not in self.sources:
            return None
        path, where = self.sources[name]
        if isinstance(where, int):
            return layer(path, where)
        x, y, w, h, index = where
        return layer(path, index).crop((x, y, x + w, y + h))

    def get(self, icon: str | None) -> str | None:
        if not icon or icon not in self.sources:
            return None
        if icon not in self.names:
            name = hashlib.md5(icon.encode()).hexdigest()[:12] + ".webp"  # stable : le navigateur peut le garder
            if not (self.out / name).exists():
                self.image(icon).save(self.out / name, quality=88)
            self.names[icon] = name
        return self.names[icon]
