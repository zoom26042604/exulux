import gzip
import json
import random
import subprocess
import sys

import pytest

from exulux.app import patch
from exulux.paths import ROOT

sys.path.append(str(ROOT / "packaging"))
from pack import write_pack  # noqa: E402

BIG = random.Random(1).randbytes(300_000)  # cannot be compressed
OLD = {"Exulux.exe": b"old", "_internal/a.dll": b"same", "_internal/b/c.txt": b"before", "_internal/old.dist-info/gone.txt": b"x", "_internal/big": BIG}
NEW = {"Exulux.exe": b"new", "_internal/a.dll": b"same", "_internal/b/c.txt": b"after", "_internal/n/new.txt": b"", "_internal/big": BIG}


def write(folder, files):
    for path, data in files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(data)
    return folder


def content(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


@pytest.fixture
def program(tmp_path):
    return write(tmp_path / "program", OLD | {"unins000.exe": b"u"})


@pytest.fixture
def published(tmp_path):
    (tmp_path / "out").mkdir()
    pack, listed = write_pack(write(tmp_path / "new", NEW), "9.0.0", tmp_path / "out")
    return pack.read_bytes(), patch.read_list(listed.read_bytes(), "9.0.0", pack.stat().st_size)


def download(program, published):
    pack, files = published
    asked = []

    def read(start, end):
        asked.append(end - start)
        yield pack[start:end]
    patch.fetch(program, patch.missing(program, files), read)
    patch.finish(program, "9.0.0", files)
    return asked


class Process:
    """A new version that shows its page, or stops."""
    def __init__(self, program, code=None):
        self.code = code
        if code is None:
            (program / patch.PREVIOUS / patch.WORKS).touch()

    def poll(self):
        return self.code


def test_only_what_changed_is_downloaded_then_replaced(program, published):
    assert sum(download(program, published)) < 1000 and patch.waiting(program) == "9.0.0"
    assert content(program).items() >= OLD.items()  # nothing moves before it starts again
    assert patch.apply(program, Process)
    patch.started(program)
    assert content(program) == NEW | {"unins000.exe": b"u"} and not patch.waiting(program)
    assert not (program / "_internal/old.dist-info").exists()  # empty, it would hide the number of the new version


def test_a_cut_download_goes_on_and_is_never_installed(program, published):
    pack, files = published
    first = dict([next(iter(patch.missing(program, files).items()))])
    patch.fetch(program, first, lambda a, b: iter([pack[a:b]]))
    assert not patch.waiting(program) and patch.missing(program, files).keys() == {"_internal/b/c.txt", "_internal/n/new.txt"}


@pytest.mark.parametrize("spoil", [lambda d: d[:20], lambda d: bytes([*d[:-20], d[-20] ^ 1, *d[-19:]])])
def test_a_spoiled_file_is_refused(program, published, spoil):
    pack, files = published
    with pytest.raises((ValueError, EOFError, OSError, patch.lzma.LZMAError)):
        patch.fetch(program, {"Exulux.exe": files["Exulux.exe"]}, lambda a, b: iter([spoil(pack[a:b])]))
    assert not (program / patch.NEXT / "Exulux.exe").exists()


def test_the_version_before_comes_back_if_the_new_one_stops(program, published):
    download(program, published)
    codes, seen = iter([1, 0]), []

    def start(folder):
        seen.append((folder / "Exulux.exe").read_bytes())
        return Process(folder, next(codes))
    assert patch.apply(program, start) and seen == [b"new", b"old"]
    assert content(program) == OLD | {"unins000.exe": b"u", patch.FAILED: b"9.0.0"}
    assert patch.failed(program) == "9.0.0" and not (program / "_internal/n").exists()


def test_closing_the_new_version_at_once_is_not_a_failure(program, published):
    download(program, published)
    assert patch.apply(program, lambda folder: Process(folder, 0))
    assert (program / "Exulux.exe").read_bytes() == b"new" and not patch.failed(program)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows holds open files")
def test_a_file_in_use_leaves_everything_in_place(program, published):
    download(program, published)
    with (program / "_internal/b/c.txt").open("rb"):  # Python does not let others move it
        assert not patch.apply(program, Process)
    assert content(program) == OLD | {"unins000.exe": b"u", patch.FAILED: b"9.0.0"}


@pytest.mark.parametrize("path", ["../x", "_internal/../../x", "C:/x", "/x", "_internal/a\\..\\b", "_internal//x", "unins000.exe", "_internal/x:y", "_next/x"])
def test_a_list_cannot_reach_outside_the_program(path):
    good = ["0" * 64, 1, 0, 1]
    make = lambda files, **more: gzip.compress(json.dumps({"format": 1, "version": "9.0.0", "files": files} | more).encode())
    assert patch.read_list(make({"Exulux.exe": good}), "9.0.0", 1)
    for wrong in (make({"Exulux.exe": good, path: good}), make({"Exulux.exe": good}, version="8.0.0"), make({"Exulux.exe": ["0" * 64, 1, 0, 2]}), make({})):
        with pytest.raises(ValueError):
            patch.read_list(wrong, "9.0.0", 1)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows holds running programs")
def test_a_running_program_can_be_replaced(tmp_path):
    base = patch.Path(sys.base_prefix)
    for f in ("python.exe", f"python{sys.version_info[0]}{sys.version_info[1]}.dll", "vcruntime140.dll"):
        patch.shutil.copy(base / f, tmp_path / f)
    code = "import time; print('up', flush=True); time.sleep(20)"
    p = subprocess.Popen([str(tmp_path / "python.exe"), "-c", code], env=patch.os.environ | {"PYTHONHOME": str(base)}, stdout=subprocess.PIPE)
    try:
        assert p.stdout.readline()
        with pytest.raises(PermissionError):
            (tmp_path / "python.exe").unlink()
        patch._move(tmp_path / "python.exe", tmp_path / "old" / "python.exe")
        (tmp_path / "python.exe").write_bytes(b"new")
        assert p.poll() is None
    finally:
        p.kill()
        p.wait()
