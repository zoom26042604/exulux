"""Files of a version one by one, for small updates (src/exulux/app/patch.py reads them)."""
import gzip
import json
import lzma
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from exulux.app.patch import INSIDE, PROGRAM, digest

OURS = (PROGRAM, f"{INSIDE}exulux", f"{INSIDE}leagues", f"{INSIDE}base_library")  # change with each version: side by side, so asked for together


def write_pack(program: Path, version: str, out: Path) -> tuple[Path, Path]:
    paths = sorted((f.relative_to(program).as_posix() for f in program.rglob("*") if f.is_file()), key=lambda p: (not p.startswith(OURS), p))
    pack, files, place = out / f"Exulux-Files-{version}.pack", {}, 0
    with pack.open("wb") as f, ThreadPoolExecutor() as threads:  # lzma lets the other threads run
        for path, data in zip(paths, threads.map(lambda p: lzma.compress((program / p).read_bytes()), paths)):
            f.write(data)
            files[path] = [digest(program / path), (program / path).stat().st_size, place, len(data)]
            place += len(data)
    listed = out / f"Exulux-Files-{version}.json.gz"
    text = json.dumps({"format": 1, "version": version, "files": files}, ensure_ascii=False, separators=(",", ":"))
    listed.write_bytes(gzip.compress(text.encode(), mtime=0))
    return pack, listed
