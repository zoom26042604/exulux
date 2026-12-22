"""New version of Exulux: looks at the latest one published on GitHub, downloads its installer and starts it.

Nothing is downloaded before the player agrees. The installer only runs if its SHA-256 is the one GitHub gives for this file.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from threading import Event, Thread

from ..paths import FROZEN
from .store import Store

REPO = "zoom26042604/exulux"
PAGES = f"https://github.com/{REPO}/"
EVERY = 6 * 3600
BLOCK = 1 << 18


def _open(url: str):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "exulux"}), timeout=30)


def latest() -> dict:
    with _open(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
        return json.load(r)


def _number(text: str) -> tuple[int, ...]:
    return tuple(map(int, re.findall(r"\d+", text)[:3]))


def _read(found: dict) -> dict:
    """What we keep of a release. Its installer is left out if anything about it is unexpected."""
    number = found["tag_name"].removeprefix("v")
    out = {"version": number, "url": found["html_url"],
           "notes": [x[2:].strip() for x in (found.get("body") or "").splitlines() if x.startswith("- ")]}
    for a in found.get("assets") or []:
        if (a["name"] == f"Exulux-Setup-{number}.exe" and a["browser_download_url"].startswith(f"{PAGES}releases/download/")
                and re.fullmatch(r"\d+(\.\d+)+", number) and re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or "")):
            out["file"] = {"name": a["name"], "url": a["browser_download_url"], "size": a["size"], "sha256": a["digest"][7:]}
    return out


def newer(store: Store, now: bool = False) -> dict | None:
    """{version, url, notes, file?} if there is a newer version than the installed one. `now`: ask GitHub again."""
    known = store.get("release") or {"at": 0}
    if now or store.get("ask-versions", True) and time.time() - known["at"] > EVERY:
        fresh = {"at": time.time()}
        try:
            fresh |= _read(latest())
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            if now:
                raise ValueError("GitHub does not answer. Check your connection, then try again.") from None
            fresh = known | fresh  # no network: what we knew stays true
        store.set("release", known := fresh)
    if not _number(known.get("version", "")) > _number(version("exulux")) or not known["url"].startswith(PAGES):
        return None
    return {"notes": []} | {k: v for k, v in known.items() if k != "at"}


class Updater:
    """Downloads the installer, checks it, then hands it to `install`, which closes the window."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.install: Callable[[Path], None] | None = None  # given by the window; nothing can be installed from a browser
        self.state: dict = {"step": "idle"}
        self._stop = Event()
        shutil.rmtree(folder, ignore_errors=True)  # the installer of the last update

    def possible(self) -> bool:
        return bool(self.install) and FROZEN and (Path(sys.executable).parent / "unins000.exe").is_file()

    def start(self, file: dict) -> None:
        if self.state["step"] in ("download", "install"):
            return
        self._stop.clear()
        self.state = {"step": "download", "done": 0, "size": file["size"]}
        Thread(target=self._run, args=(file,), daemon=True).start()

    def cancel(self) -> None:
        self._stop.set()

    def _run(self, file: dict) -> None:
        try:
            path = self._download(file)
            if not path:
                self.state = {"step": "idle"}
                return
            self.state = {"step": "install"}
            assert self.install
            self.install(path)
        except Exception as e:
            shutil.rmtree(self.folder, ignore_errors=True)
            reason = str(e) if isinstance(e, ValueError) else "The download stopped. Check your connection, then try again."
            print("Update:", repr(e))
            self.state = {"step": "failed", "error": reason}

    def _download(self, file: dict) -> Path | None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path, seen, done = self.folder / file["name"], hashlib.sha256(), 0
        with _open(file["url"]) as r, path.open("wb") as out:
            while block := r.read(BLOCK):
                done += len(block)
                if self._stop.is_set() or done > file["size"]:
                    break
                seen.update(block)
                out.write(block)
                self.state = {"step": "download", "done": done, "size": file["size"]}
        if self._stop.is_set():
            path.unlink()
            return None
        if done != file["size"] or seen.hexdigest() != file["sha256"]:
            raise ValueError("The downloaded file is not the published one, so it was deleted. Try again later.")
        return path


def run_installer(path: Path) -> None:
    """Starts the installer, which waits for this program to end, replaces it and opens it again (see packaging/installer.iss)."""
    # What PyInstaller sets for this program must not reach the next one
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen([str(path), "/SILENT", "/NORESTART", "/update=yes", f"/LOG={path.with_name('install.log')}"],
                     env=env, cwd=path.parent, close_fds=True)
