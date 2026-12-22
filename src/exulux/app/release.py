"""New version of Exulux: looks at the latest one published on GitHub, and installs it when the player agrees.

Only the files that changed are downloaded (patch.py). The whole installer is used when they weigh too much, or when anything goes wrong.
Everything downloaded is checked against the SHA-256 that GitHub gives: the one of the installer, or of the list of files, which has theirs.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import suppress
from importlib.metadata import version
from pathlib import Path
from threading import Event, Thread

from ..paths import FROZEN
from . import patch
from .store import Store

REPO = "zoom26042604/exulux"
PAGES = f"https://github.com/{REPO}/"
EVERY = 6 * 3600
BLOCK = 1 << 18
WORTH = .6  # above this part of the installer, a small update is not worth it
MAX_LIST = 1 << 22


class Cancelled(Exception):
    pass


def _open(url: str, start: int = 0, end: int | None = None):
    """The file, or a part of it. A server that sends the whole file instead is refused."""
    part = {"Range": f"bytes={start}-{'' if end is None else end - 1}"} if start or end is not None else {}
    answer = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "exulux"} | part), timeout=30)
    if part and answer.status != 206:
        answer.close()
        raise ValueError("GitHub did not send a part of the file")
    return answer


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
    names = {f"Exulux-Setup-{number}.exe": "file", f"Exulux-Files-{number}.json.gz": "list", f"Exulux-Files-{number}.pack": "pack"}
    for a in found.get("assets") or []:
        if (a["name"] in names and a["browser_download_url"].startswith(f"{PAGES}releases/download/")
                and re.fullmatch(r"\d+(\.\d+)+", number) and re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or "")):
            out[names[a["name"]]] = {"name": a["name"], "url": a["browser_download_url"], "size": a["size"], "sha256": a["digest"][7:]}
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
    """Downloads the new version. Its files then wait next to the program for `restart`; the whole installer goes to `install`.
    Both are given by the window, and close it."""

    def __init__(self, folder: Path, program: Path | None = None):
        self.folder, self.program = folder, program or Path(sys.executable).parent
        self.install: Callable[[Path], None] | None = None  # nothing can be installed from a browser
        self.restart: Callable[[], None] | None = None
        self.state: dict = {"step": "idle"}
        self._stop = Event()
        self._weights: dict[str, int | None] = {}  # what each version has to download, in bytes
        for file in folder.glob("*"):  # the installer of the last update, but not one that was cut
            if not (file.suffix == ".part" and _number(file.name) > _number(version("exulux"))):
                with suppress(OSError):  # the installer may still be closing
                    file.unlink()

    def possible(self) -> bool:
        return bool(self.install) and FROZEN and (self.program / "unins000.exe").is_file()

    def weight(self, found: dict) -> int | None:
        """Size of the download, or None while it is not known. The first time, the list of files is read behind the page."""
        number = found["version"]
        if number not in self._weights:
            self._weights[number] = None
            Thread(target=self._weigh, args=(found,), daemon=True).start()
        return self._weights[number]

    def _weigh(self, found: dict) -> None:
        small = None
        try:
            small = self._small(found)
        except Exception as e:  # the installer is there for that
            print("Update:", repr(e))
        self._weights[found["version"]] = sum(f[3] for f in small[1].values()) if small else found["file"]["size"]

    def start(self, found: dict) -> None:
        if self.state["step"] in ("download", "ready", "install"):
            return
        self._stop.clear()
        self.state = {"step": "download", "done": 0, "size": self._weights.get(found["version"]) or found["file"]["size"]}
        Thread(target=self._run, args=(found,), daemon=True).start()

    def cancel(self) -> None:
        self._stop.set()

    def _run(self, found: dict) -> None:
        try:
            if self._light(found):
                self.state = {"step": "ready"}
                return
            path = self._download(found["file"])
            self.state = {"step": "install"}
            assert self.install
            self.install(path)
        except Cancelled:
            self.state = {"step": "idle"}
        except Exception as e:
            reason = str(e) if isinstance(e, ValueError) else "The download stopped. Check your connection, then try again: it goes on from there."
            print("Update:", repr(e))
            self.state = {"step": "failed", "error": reason}

    def _small(self, found: dict) -> tuple[dict, dict] | None:
        """All the files of the version, and those to download. None if the installer is the better way."""
        if "list" not in found or "pack" not in found or patch.failed(self.program) == found["version"] or found["list"]["size"] > MAX_LIST:
            return None
        with _open(found["list"]["url"]) as r:
            data = r.read(MAX_LIST + 1)
        if hashlib.sha256(data).hexdigest() != found["list"]["sha256"]:
            raise ValueError("not the published list of files")
        files = patch.read_list(data, found["version"], found["pack"]["size"])
        needed = patch.missing(self.program, files)
        return (files, needed) if sum(f[3] for f in needed.values()) <= WORTH * found["file"]["size"] else None

    def _light(self, found: dict) -> bool:
        try:
            if not (small := self._small(found)):
                return False
            files, needed = small
            self.state = {"step": "download", "done": 0, "size": sum(f[3] for f in needed.values())}

            def read(start: int, end: int) -> Iterator[bytes]:
                with _open(found["pack"]["url"], start, end) as r:
                    yield from self._blocks(r, end - start)

            patch.fetch(self.program, needed, read)
            patch.finish(self.program, found["version"], files)
            return True
        except Cancelled:
            raise
        except Exception as e:
            print("Update: the installer is used instead.", repr(e))
            return False

    def _blocks(self, answer, size: int) -> Iterator[bytes]:
        """At most `size` bytes and one block, counted in the progress."""
        while size >= 0 and (block := answer.read(BLOCK)):
            if self._stop.is_set():
                raise Cancelled
            size -= len(block)
            self.state = self.state | {"done": self.state["done"] + len(block)}
            yield block

    def _download(self, file: dict) -> Path:
        """The installer. A download that was cut goes on where it stopped."""
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / file["name"]
        part = path.with_name(path.name + ".part")
        have = part.stat().st_size if part.is_file() else 0
        if have > file["size"]:
            part.unlink()
            have = 0
        self.state = {"step": "download", "done": have, "size": file["size"]}
        if have < file["size"]:
            with _open(file["url"], have) as r, part.open("ab") as out:
                for block in self._blocks(r, file["size"] - have):
                    out.write(block)
        size = part.stat().st_size
        if size < file["size"]:
            raise OSError("cut")
        if size > file["size"] or patch.digest(part) != file["sha256"]:
            part.unlink()
            raise ValueError("The downloaded file is not the published one, so it was deleted. Try again later.")
        part.replace(path)
        return path


def run_installer(path: Path) -> None:
    """Starts the installer, which waits for this program to end, replaces it and opens it again (see packaging/installer.iss)."""
    # What PyInstaller sets for this program must not reach the next one
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen([str(path), "/SILENT", "/NORESTART", "/update=yes", f"/LOG={path.with_name('install.log')}"],
                     env=env, cwd=path.parent, close_fds=True)
