import json
from pathlib import Path

import pytest

from poe2_builder.league import active_league, all_leagues


def write_league(root: Path, id: str, start: str, end: str | None, patches=()) -> None:
    folder = root / id
    folder.mkdir()
    (folder / "league.json").write_text(json.dumps({
        "id": id, "name": f"League {id}", "start": start, "end": end, "treeVersion": id.replace(".", "_"),
        "pobCommit": "abc", "patches": list(patches)}), encoding="utf-8")


def test_active_league_is_the_one_without_end_date(tmp_path):
    write_league(tmp_path, "1.0", "2026-12-11", "2027-04-20")
    write_league(tmp_path, "1.1", "2027-04-30", None)
    assert [x.id for x in all_leagues(tmp_path)] == ["1.0", "1.1"]
    assert active_league(tmp_path).tree_version == "1_1"


@pytest.mark.parametrize("ends", [("2027-04-20", "2027-08-20"), (None, None)])
def test_there_must_be_exactly_one_active_league(tmp_path, ends):
    write_league(tmp_path, "1.0", "2026-12-11", ends[0])
    write_league(tmp_path, "1.1", "2027-04-30", ends[1])
    with pytest.raises(RuntimeError, match="exactement une league"):
        active_league(tmp_path)


def test_game_version_is_the_latest_patch(tmp_path):
    write_league(tmp_path, "1.0", "2026-12-11", None, [
        {"version": "1.0.0c", "hotfix": 5, "date": "2026-12-18"}, {"version": "1.0.0b", "date": "2026-12-14"}])
    assert active_league(tmp_path).game_version == "1.0.0c Hotfix 5"


def test_project_leagues_are_valid():
    assert active_league().builds.is_dir()
