import hashlib
import io

import pytest

from exulux.app import release
from exulux.app.store import Store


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


@pytest.mark.parametrize("sent, step", [(DATA, "install"), (DATA[:-1], "failed"), (b"x" * len(DATA), "failed"), (DATA + b"x", "failed")])
def test_installer_only_runs_if_it_is_the_published_file(tmp_path, monkeypatch, sent, step):
    monkeypatch.setattr(release, "_open", lambda url: io.BytesIO(sent))
    updater, ran = release.Updater(tmp_path / "update"), []
    updater.install = ran.append
    updater._run(release._read(published())["file"])
    assert updater.state["step"] == step and len(ran) == (step == "install")
    assert (tmp_path / "update").exists() == (step == "install")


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
