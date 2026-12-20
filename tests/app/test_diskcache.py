"""Results kept on disk between two launches."""
from exulux.app.diskcache import DiskCache


def test_a_result_comes_back_after_reopening_and_not_for_another_version(tmp_path):
    file = tmp_path / "results.db"
    first = DiskCache(file, "1.0")
    first.put(("state", "goal 2", None), {"stage": [1, 2], "name": "Titan"})
    first.close()
    again = DiskCache(file, "1.0")
    assert again.get(("state", "goal 2", None)) == {"stage": [1, 2], "name": "Titan"}
    assert again.get(("other", "goal 2", None)) is None
    again.close()
    newer = DiskCache(file, "1.1")
    assert newer.get(("state", "goal 2", None)) is None
    newer.close()


def test_what_json_would_change_stays_out(tmp_path):
    cache = DiskCache(tmp_path / "results.db", "1.0")
    cache.put(("a",), {1: "number as key"})
    cache.put(("b",), ("a", "tuple"))
    assert cache.get(("a",)) is None and cache.get(("b",)) is None
    cache.close()
