"""New version of Exulux: looks at the latest one published on GitHub, once a day at most."""
from __future__ import annotations

import json
import re
import time
import urllib.request
from importlib.metadata import version

from .store import Store

REPO = "zoom26042604/exulux"
EVERY = 24 * 3600


def download() -> dict:
    request = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                     headers={"User-Agent": "exulux", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=10) as r:
        return json.load(r)


def _number(text: str) -> tuple[int, ...]:
    return tuple(map(int, re.findall(r"\d+", text)[:3]))


def newer(store: Store) -> dict | None:
    """{version, url} if there is a newer version than the installed one. Nothing without network."""
    known = store.get("release") or {"at": 0}
    if time.time() - known["at"] > EVERY:
        known = {"at": time.time()}
        try:
            found = download()
            known |= {"version": found["tag_name"].removeprefix("v"), "url": found["html_url"]}
        except (OSError, ValueError, KeyError):
            pass
        store.set("release", known)
    if not _number(known.get("version", "")) > _number(version("exulux")) or not known["url"].startswith(f"https://github.com/{REPO}/"):
        return None
    return {"version": known["version"], "url": known["url"]}
