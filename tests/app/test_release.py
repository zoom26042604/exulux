from exulux.app import release
from exulux.app.store import Store


def test_new_version_is_asked_once_a_day(tmp_path, monkeypatch):
    store, asked = Store(tmp_path / "c.db"), []

    def fake():
        asked.append(1)
        return {"tag_name": "v99.0.0", "html_url": f"https://github.com/{release.REPO}/releases/tag/v99.0.0"}

    monkeypatch.setattr(release, "download", fake)
    assert release.newer(store)["version"] == release.newer(store)["version"] == "99.0.0"
    assert len(asked) == 1


def test_older_foreign_or_missing_version_is_ignored(tmp_path, monkeypatch):
    def offline():
        raise OSError

    old = {"tag_name": "v0.9.0", "html_url": f"https://github.com/{release.REPO}/releases/tag/v0.9.0"}
    foreign = {"tag_name": "v99.0.0", "html_url": "https://evil.example/"}
    for i, answer in enumerate((lambda: old, lambda: foreign, dict, offline)):
        monkeypatch.setattr(release, "download", answer)
        assert release.newer(Store(tmp_path / f"{i}.db")) is None
