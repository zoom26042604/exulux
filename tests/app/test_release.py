import hashlib
import io
import random
import sys

import pytest

from exulux.app import patch, release
from exulux.app.store import Store
from exulux.paths import ROOT

sys.path.append(str(ROOT / "packaging"))
from pack import write_pack  # noqa: E402


def test_new_version_is_not_asked_every_time(tmp_path, monkeypatch):
    store, asked = Store(tmp_path / "c.db"), []

    def fake():
        asked.append(1)
        return {"tag_name": "v99.0.0", "html_url": f"https://github.com/{release.REPO}/releases/tag/v99.0.0"}

    monkeypatch.setattr(release, "latest", fake)
    assert release.newer(store)["version"] == release.newer(store)["version"] == "99.0.0"
    assert len(asked) == 1


def test_older_foreign_or_missing_version_is_ignored(tmp_path, monkeypatch):
    def offline():
        raise OSError

    old = {"tag_name": "v0.9.0", "html_url": f"https://github.com/{release.REPO}/releases/tag/v0.9.0"}
    foreign = {"tag_name": "v99.0.0", "html_url": "https://evil.example/"}
    for i, answer in enumerate((lambda: old, lambda: foreign, dict, offline)):
        monkeypatch.setattr(release, "latest", answer)
        assert release.newer(Store(tmp_path / f"{i}.db")) is None


DATA = b"installer" * 100_000


def published(**changes) -> dict:
    asset = {"name": "Exulux-Setup-99.0.0.exe", "size": len(DATA), "digest": "sha256:" + hashlib.sha256(DATA).hexdigest(),
             "browser_download_url": f"{release.PAGES}releases/download/v99.0.0/Exulux-Setup-99.0.0.exe"} | changes
    return {"tag_name": "v99.0.0", "html_url": f"{release.PAGES}releases/tag/v99.0.0", "body": "- New page\n- Fix", "assets": [asset]}


def test_only_the_expected_installer_is_offered(tmp_path, monkeypatch):
    cases = [({}, True), ({"digest": None}, False), ({"digest": "md5:1"}, False), ({"name": "other.exe"}, False),
             ({"browser_download_url": "https://evil.example/Exulux-Setup-99.0.0.exe"}, False)]
    for i, (changes, offered) in enumerate(cases):
        monkeypatch.setattr(release, "latest", lambda changes=changes: published(**changes))
        found = release.newer(Store(tmp_path / f"{i}.db"))
        assert found["notes"] == ["New page", "Fix"] and ("file" in found) == offered


def test_asking_now_says_when_there_is_no_network(tmp_path, monkeypatch):
    store = Store(tmp_path / "c.db")
    monkeypatch.setattr(release, "latest", published)
    assert release.newer(store)

    def offline():
        raise OSError
    monkeypatch.setattr(release, "latest", offline)
    with pytest.raises(ValueError):
        release.newer(store, now=True)
    assert release.newer(store)["version"] == "99.0.0"  # still known


@pytest.fixture
def updater(tmp_path):
    (tmp_path / "program").mkdir()
    made = release.Updater(tmp_path / "update", tmp_path / "program")
    made.ran = []
    made.install = made.ran.append
    return made


@pytest.mark.parametrize("sent, step", [(DATA, "install"), (DATA[:-1], "failed"), (b"x" * len(DATA), "failed"), (DATA + b"x", "failed")])
def test_installer_only_runs_if_it_is_the_published_file(updater, monkeypatch, sent, step):
    monkeypatch.setattr(release, "_open", lambda url, start=0, end=None: io.BytesIO(sent[start:end]))
    updater._run(release._read(published()))
    assert updater.state["step"] == step and len(updater.ran) == (step == "install")
    assert (updater.folder / "Exulux-Setup-99.0.0.exe").exists() == (step == "install")


def test_a_cut_installer_goes_on_where_it_stopped(updater, monkeypatch):
    asked = []

    def answer(url, start=0, end=None):
        asked.append(start)
        return io.BytesIO(DATA[start:500_000] if len(asked) == 1 else DATA[start:])
    monkeypatch.setattr(release, "_open", answer)
    updater._run(release._read(published()))
    assert updater.state["step"] == "failed"
    updater = release.Updater(updater.folder, updater.program)  # Exulux was closed meanwhile
    ran = []
    updater.install = ran.append
    updater._run(release._read(published()))
    assert asked == [0, 500_000] and ran[0].read_bytes() == DATA


def small_update(tmp_path, monkeypatch, spoil=lambda b: b):
    """A version whose program changed, next to a big file that did not."""
    big = random.Random(1).randbytes(700_000)
    for folder, exe in (("program", b"old"), ("new", b"new")):
        (tmp_path / folder / "_internal").mkdir(parents=True, exist_ok=True)
        (tmp_path / folder / "Exulux.exe").write_bytes(exe)
        (tmp_path / folder / "_internal" / "big").write_bytes(big)
    files = {f.name: f.read_bytes() for f in write_pack(tmp_path / "new", "99.0.0", tmp_path)} | {"Exulux-Setup-99.0.0.exe": DATA}
    found = published()
    found["assets"] = [{"name": n, "size": len(d), "digest": "sha256:" + hashlib.sha256(d).hexdigest(),
                        "browser_download_url": f"{release.PAGES}releases/download/v99.0.0/{n}"} for n, d in files.items()]
    sent = {n: spoil(d) if n.startswith("Exulux-Files") else d for n, d in files.items()}
    monkeypatch.setattr(release, "_open", lambda url, start=0, end=None: io.BytesIO(sent[url.rsplit("/", 1)[1]][start:end]))
    return release._read(found)


def test_small_update_waits_for_the_restart(updater, tmp_path, monkeypatch):
    found = small_update(tmp_path, monkeypatch)
    updater._weigh(found)
    assert updater.weight(found) < 1000
    updater._run(found)
    assert updater.state == {"step": "ready"} and not updater.ran and patch.waiting(updater.program) == "99.0.0"


@pytest.mark.parametrize("problem", ["spoiled", "failed before", "everything changed"])
def test_the_installer_is_used_when_the_small_update_cannot_be(updater, tmp_path, monkeypatch, problem):
    found = small_update(tmp_path, monkeypatch, (lambda b: b[:-9] + b"spoiled!!") if problem == "spoiled" else lambda b: b)
    if problem == "failed before":
        (updater.program / patch.FAILED).write_text("99.0.0")
    if problem == "everything changed":
        (updater.program / "_internal" / "big").unlink()
    updater._run(found)
    assert updater.state == {"step": "install"} and len(updater.ran) == 1 and not patch.waiting(updater.program)


def test_a_cancelled_update_changes_nothing(updater, tmp_path, monkeypatch):
    found = small_update(tmp_path, monkeypatch)
    updater.cancel()
    updater._run(found)
    assert updater.state == {"step": "idle"} and not updater.ran and not patch.waiting(updater.program)


def test_update_is_refused_outside_the_installed_program(tmp_path):
    updater = release.Updater(tmp_path / "update")
    updater.install = print
    assert not updater.possible()


def test_nothing_is_asked_when_the_player_turned_it_off(tmp_path, monkeypatch):
    store, asked = Store(tmp_path / "c.db"), []

    def fake():
        asked.append(1)
        return {"tag_name": "v99.0.0", "html_url": f"https://github.com/{release.REPO}/releases/tag/v99.0.0"}

    monkeypatch.setattr(release, "latest", fake)
    store.set("ask-versions", False)
    assert release.newer(store) is None and not asked
    assert release.newer(store, now=True)["version"] == "99.0.0" and len(asked) == 1  # the player asked
