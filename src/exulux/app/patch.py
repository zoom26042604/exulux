"""Small updates: only the files that differ from the installed ones are downloaded.

A version is published with a pack, all its files one after the other, each compressed on its own, and with the list of these files
(packaging/pack.py). Compared with the program, the list says which parts of the pack to ask for, whatever the installed version is.
New files wait in `_next`, next to the program. Windows cannot delete a program that runs, but it can rename it: `swap` moves the old files to
`_previous` and the new ones in, then `guard` puts the old ones back if the new version does not start.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import lzma
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import suppress
from pathlib import Path

NEXT, PREVIOUS, FAILED = "_next", "_previous", "_failed"  # in the folder of the program
READY, WORKS = "ready.json", "works"
PROGRAM, INSIDE = "Exulux.exe", "_internal/"
GAP = 1 << 16  # two parts this close are asked for together
MAX_FILE = 1 << 28


def digest(file: Path) -> str:
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_list(data: bytes, version: str, pack_size: int) -> dict[str, list]:
    """{path: [SHA-256, size, place in the pack, size there]}. Refused as a whole if anything is unexpected."""
    found = json.loads(gzip.decompress(data))
    files = found["files"]
    if found["format"] != 1 or found["version"] != version or PROGRAM not in files:
        raise ValueError("unexpected list of files")
    for path, (sha, size, place, packed) in files.items():
        inside = path == PROGRAM or path.startswith(INSIDE) and re.fullmatch(r"[^\\:*?\"<>|\x00-\x1f]+", path)
        if not inside or any(p in ("", ".", "..") for p in path.split("/")) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError(f"unexpected file: {path}")
        if not (0 <= size <= MAX_FILE and 0 <= place and 0 <= packed and place + packed <= pack_size):
            raise ValueError(f"unexpected size: {path}")
    return files


def _same(file: Path, sha: str, size: int) -> bool:
    return file.is_file() and file.stat().st_size == size and digest(file) == sha


def missing(program: Path, files: dict[str, list]) -> dict[str, list]:
    """The files to download: neither installed nor already waiting from a download that was cut."""
    return {p: f for p, f in files.items() if not _same(program / p, *f[:2]) and not _same(program / NEXT / p, *f[:2])}


def spans(files: dict[str, list]) -> list[tuple[int, int, list[str]]]:
    """Parts of the pack to ask for: (start, end, files), neighbours together."""
    out: list[tuple[int, int, list[str]]] = []
    for path, (_, _, place, packed) in sorted(files.items(), key=lambda x: x[1][2]):
        if out and place - out[-1][1] <= GAP:
            out[-1] = (out[-1][0], max(out[-1][1], place + packed), [*out[-1][2], path])
        else:
            out.append((place, place + packed, [path]))
    return out


def fetch(program: Path, files: dict[str, list], read: Callable[[int, int], Iterator[bytes]]) -> None:
    """Downloads `files` to `_next`. `read(start, end)` gives that part of the pack, in blocks."""
    for start, end, paths in spans(files):
        got = b"".join(read(start, end))
        for path in paths:
            sha, size, place, packed = files[path]
            unpack = lzma.LZMADecompressor()
            data = unpack.decompress(got[place - start:place - start + packed], size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
                raise ValueError(f"not the published file: {path}")
            file = program / NEXT / path
            file.parent.mkdir(parents=True, exist_ok=True)
            part = file.with_name(file.name + ".part")
            part.write_bytes(data)
            part.replace(file)


def finish(program: Path, version: str, files: dict[str, list]) -> None:
    """Everything is there: written last, so a download that was cut is never installed."""
    installed = {f.relative_to(program).as_posix() for f in (program / INSIDE).rglob("*") if f.is_file()}
    new = [p for p, f in files.items() if not _same(program / p, *f[:2])]
    (program / NEXT / READY).write_text(json.dumps({"version": version, "new": new, "gone": sorted(installed - files.keys())}), encoding="utf-8")


def waiting(program: Path) -> str | None:
    """Version ready to replace this one."""
    try:
        return json.loads((program / NEXT / READY).read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return None


def _move(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    for wait in (.1, .3, 1, 0):  # an antivirus can hold a new file for a moment
        try:
            return source.rename(target)
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def _drop_empty(program: Path, files: list[Path]) -> None:
    """Folders left without files. An empty `exulux-<version>.dist-info` would hide the number of the version in place."""
    for file in files:
        folder = file.parent
        while folder != program and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent


def _undo(program: Path, moves: list[tuple[Path, Path]]) -> None:
    for source, target in reversed(moves):
        _move(target, source)
    with suppress(OSError):
        _drop_empty(program, [target for _, target in moves])


def swap(program: Path) -> list[tuple[Path, Path]]:
    """Puts the waiting version in place and returns the moves, for `_undo`. If one of them fails, nothing has changed."""
    ready = json.loads((program / NEXT / READY).read_text(encoding="utf-8"))
    shutil.rmtree(program / PREVIOUS, ignore_errors=True)
    moves: list[tuple[Path, Path]] = []
    try:
        for path in sorted([*ready["new"], *ready["gone"]], key=lambda p: p == PROGRAM):  # the program itself last
            steps = [(program / path, program / PREVIOUS / path)] if (program / path).exists() else []
            for step in [*steps, *([(program / NEXT / path, program / path)] if path in ready["new"] else [])]:
                _move(*step)
                moves.append(step)
        _drop_empty(program, [program / path for path in ready["gone"]])
    except OSError:
        _undo(program, moves)
        raise
    shutil.rmtree(program / NEXT, ignore_errors=True)
    return moves


def launch(program: Path) -> subprocess.Popen:
    # What PyInstaller sets for this program must not reach the next one
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))} | {"PYINSTALLER_RESET_ENVIRONMENT": "1"}
    return subprocess.Popen([str(program / PROGRAM)], env=env, cwd=program, close_fds=True)


def apply(program: Path, start: Callable[[Path], subprocess.Popen] = launch, patience: float = 120) -> bool:
    """Replaces this version by the waiting one and starts it. Returns False if this version has to go on.
    Then stays until the new one shows its page. If it stops with an error before that, the old one comes back."""
    version = waiting(program)
    try:
        moves = swap(program)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("Update:", repr(e))
        shutil.rmtree(program / NEXT, ignore_errors=True)
        (program / FAILED).write_text(version or "", encoding="utf-8")
        return False
    end, new = time.monotonic() + patience, None
    try:
        new = start(program)
        while time.monotonic() < end and new.poll() is None and not (program / PREVIOUS / WORKS).exists():
            time.sleep(.1)
        broken = bool(new.poll()) and not (program / PREVIOUS / WORKS).exists()
    except OSError as e:
        print("Update:", repr(e))
        broken = True
    if broken:
        _undo(program, moves)
        shutil.rmtree(program / NEXT, ignore_errors=True)  # `_undo` puts the new files back there
        (program / FAILED).write_text(version or "", encoding="utf-8")
        start(program)
    return True


def started(program: Path) -> None:
    """The page shows: the version before is no longer needed. It ends a moment after it sees `works`."""
    previous = program / PREVIOUS
    if not previous.is_dir():
        return
    (previous / WORKS).touch()
    time.sleep(1)  # the version before looks every tenth of a second
    for _ in range(50):
        shutil.rmtree(previous, ignore_errors=True)
        if not previous.exists():
            break
        time.sleep(.2)


def failed(program: Path) -> str | None:
    """Version that did not start, so the player is offered its installer instead."""
    file = program / FAILED
    return file.read_text(encoding="utf-8") if file.is_file() else None


def rename_in_windows(program: Path, version: str) -> None:
    """The version shown by the Windows list of programs, which only the installer writes otherwise."""
    if sys.platform != "win32":
        return
    import winreg
    root = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as programs:
            for i in range(winreg.QueryInfoKey(programs)[0]):
                with winreg.OpenKey(programs, winreg.EnumKey(programs, i), 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
                    try:
                        if Path(winreg.QueryValueEx(key, "InstallLocation")[0]) != program:
                            continue
                        before, name = (winreg.QueryValueEx(key, x)[0] for x in ("DisplayVersion", "DisplayName"))
                    except OSError:
                        continue
                    if before != version:
                        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, version)
                        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, name.replace(before, version))
                    return
    except OSError:
        pass
