"""Pictures of items and gems, which PoB does not have: they come from RePoE, a public export of the game data.

Both indexes and only the pictures used are kept in vendor/repoe/. Without network, the page still
shows, with PoB's own icons.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote

from ..paths import DATA, FROZEN, VENDOR

URL = "https://repoe-fork.github.io/poe2/"
CACHE = (DATA if FROZEN else VENDOR) / "repoe"
INDEXES = ("base_items.min.json", "uniques.min.json", "skill_gems.min.json")
PAUSE = 30  # seconds without asking again after a network failure
QUOTES = "ascendancies.min.json"
RETRY = 24 * 3600  # a missing name may come from a recent patch: read the indexes again, once a day at most


def download(path: str) -> bytes:
    request = urllib.request.Request(URL + quote(path), headers={"User-Agent": "python-urllib"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return r.read()


def _write(file: Path, data: bytes) -> None:
    """Several requests can want the same picture at once: the first to finish wins."""
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name(f"{file.name}.{threading.get_ident()}")
    part.write_bytes(data)
    try:
        part.replace(file)
    except PermissionError:  # Windows: another request is reading it, so it is already there
        part.unlink()


class GameArt:
    """Copies the requested picture to `out` and returns its file name, or None if it cannot be found."""

    def __init__(self, out: Path, cache: Path = CACHE):
        self.out, self.cache, self.offline = out, cache, 0.0  # time until which the network is left alone
        self._turns = threading.Semaphore(4)  # the source is a free service: a few downloads at a time
        self.files: dict[tuple[str, str], str] | None = None
        self._quotes: dict[str, dict] | None = None
        self._loading = threading.Lock()
        self.allowed = True
        out.mkdir(parents=True, exist_ok=True)

    def allow(self, on: bool) -> None:
        """The player can refuse downloads: the pictures already there still show."""
        with self._loading:
            self.allowed, self.offline, self.files, self._quotes = on, 0.0, None, None

    def _cached(self, name: str, refresh: bool = False) -> Path | None:
        file = self.cache / name
        if self.allowed and time.monotonic() >= self.offline and (refresh or not file.exists()):
            try:
                with self._turns:
                    data = download(name)
                _write(file, data)
            except OSError as e:
                if getattr(e, "code", None) != 404:  # a missing picture is not an outage
                    self.offline = time.monotonic() + PAUSE
                print(f"Game picture unavailable ({name}): {e}")
        return file if file.exists() else None

    def _load(self, refresh: bool = False) -> None:
        files: dict[tuple[str, str], str] = {}
        bases, uniques, gems = (self._cached(n, refresh) for n in INDEXES)
        if bases:
            for item in json.loads(bases.read_text(encoding="utf-8")).values():
                source = item["visual_identity"]["dds_file"]
                kind = "support" if item["item_class"] == "Support Skill Gem" else "gem" if "Gem" in item["item_class"] else "base"
                if item["name"] and not source.endswith("BlankGem.dds"):
                    files.setdefault((kind, item["name"]), source)
        if uniques:
            for item in json.loads(uniques.read_text(encoding="utf-8")).values():
                if not item["is_alternate_art"]:
                    files.setdefault(("unique", item["name"]), item["visual_identity"]["dds_file"])
        if gems:  # the round icon of a support, the one its socket shows. Lineage gems share theirs, so they keep the picture of the item
            for gem in json.loads(gems.read_text(encoding="utf-8")).values():
                name, source = gem["base_item"]["display_name"], gem.get("icon_dds_file")
                if gem["gem_type"] == "support" and source and source.endswith(".dds"):
                    files.setdefault(("icon", name), source)
                    if not gem.get("is_lineage"):
                        files["support", name] = source
        self.files = files

    def get(self, kind: str, name: str) -> str | None:
        """`kind`: base, unique, gem, support, or icon (the round icon of a support)."""
        with self._loading:
            if self.files is None:
                self._load()
        if (kind, name) not in self.files:
            index = self.cache / INDEXES[0]
            if index.exists() and time.time() - index.stat().st_mtime > RETRY:
                self._load(refresh=True)
        source = self.files.get((kind, name))
        if not source or not (file := self._cached(source.removesuffix(".dds") + ".webp")):
            return None
        if kind == "icon":  # only read by Exulux, never shown
            return str(file)
        target = re.sub(r"\W+", "-", f"{kind}-{name}".lower()) + ".webp"
        if not (self.out / target).exists() or (self.out / target).stat().st_size != file.stat().st_size:
            _write(self.out / target, file.read_bytes())
        return target

    def quote(self, ascendancy: str) -> dict | None:
        """What the game writes on the artwork of an ascendancy, and its colour ("199,213,255")."""
        with self._loading:
            if self._quotes is None and (file := self._cached(QUOTES)):
                self._quotes = {}
                todo = [json.loads(file.read_text(encoding="utf-8"))]
                while todo:
                    found = todo.pop()
                    if isinstance(found, dict) and found.get("name") and found.get("flavour_text"):
                        self._quotes[found["name"]] = {"text": " ".join(found["flavour_text"].split()), "colour": found.get("flavour_text_colour")}
                    todo += found.values() if isinstance(found, dict) else found if isinstance(found, list) else []
            return (self._quotes or {}).get(ascendancy)
