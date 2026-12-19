"""Images des objets et des gemmes, que PoB n'a pas : elles viennent de RePoE, un export public des données du jeu.

Les deux index et les seules images utilisées sont gardés dans vendor/repoe/. Sans réseau, la page s'affiche
quand même, avec les pictogrammes de PoB.
"""
from __future__ import annotations

import json
import re
import shutil
import time
import urllib.request
from pathlib import Path

from ..paths import DATA, FROZEN, VENDOR

URL = "https://repoe-fork.github.io/poe2/"
CACHE = (DATA if FROZEN else VENDOR) / "repoe"
INDEXES = ("base_items.min.json", "uniques.min.json")
RETRY = 24 * 3600  # un nom absent peut venir d'un patch récent : on relit les index, au plus une fois par jour


def download(path: str) -> bytes:
    request = urllib.request.Request(URL + path, headers={"User-Agent": "python-urllib"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return r.read()


class GameArt:
    """Copie dans `out` l'image demandée et renvoie son nom de fichier, ou None si elle est introuvable."""

    def __init__(self, out: Path, cache: Path = CACHE):
        self.out, self.cache, self.offline = out, cache, False
        self.files: dict[tuple[str, str], str] | None = None
        out.mkdir(parents=True, exist_ok=True)

    def _cached(self, name: str, refresh: bool = False) -> Path | None:
        file = self.cache / name
        if not self.offline and (refresh or not file.exists()):
            try:
                data = download(name)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
            except OSError as e:
                self.offline = getattr(e, "code", None) != 404  # une image absente n'est pas une panne
                print(f"Image du jeu indisponible ({name}) : {e}")
        return file if file.exists() else None

    def _load(self, refresh: bool = False) -> None:
        self.files = {}
        bases, uniques = (self._cached(n, refresh) for n in INDEXES)
        if bases:
            for item in json.loads(bases.read_text(encoding="utf-8")).values():
                source = item["visual_identity"]["dds_file"]
                kind = "support" if item["item_class"] == "Support Skill Gem" else "gem" if "Gem" in item["item_class"] else "base"
                if item["name"] and not source.endswith("BlankGem.dds"):
                    self.files.setdefault((kind, item["name"]), source)
        if uniques:
            for item in json.loads(uniques.read_text(encoding="utf-8")).values():
                if not item["is_alternate_art"]:
                    self.files.setdefault(("unique", item["name"]), item["visual_identity"]["dds_file"])

    def get(self, kind: str, name: str) -> str | None:
        """`kind` : base, unique, gem ou support."""
        if self.files is None:
            self._load()
        if (kind, name) not in self.files:
            index = self.cache / INDEXES[0]
            if index.exists() and time.time() - index.stat().st_mtime > RETRY:
                self._load(refresh=True)
        source = self.files.get((kind, name))
        if not source or not (file := self._cached(source.removesuffix(".dds") + ".webp")):
            return None
        target = re.sub(r"\W+", "-", f"{kind}-{name}".lower()) + ".webp"
        shutil.copy(file, self.out / target)
        return target
