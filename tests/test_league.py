import json
from pathlib import Path

import pytest

from exulux.league import active_league, all_leagues, create, edit


def write_league(root: Path, id: str, start: str, end: str | None, patches=()) -> None:
    folder = root / id
    folder.mkdir()
    (folder / "league.json").write_text(json.dumps({
        "id": id, "name": f"League {id}", "start": start, "end": end, "treeVersion": id.replace(".", "_"),
        "pobCommit": "abc", "pobDate": "2026-12-18", "patches": list(patches)}), encoding="utf-8")


def test_active_league_is_the_one_without_end_date(tmp_path):
    write_league(tmp_path, "1.0", "2026-12-11", "2027-04-20")
    write_league(tmp_path, "1.1", "2027-04-30", None)
    assert [x.id for x in all_leagues(tmp_path)] == ["1.0", "1.1"]
    assert active_league(tmp_path).tree_version == "1_1"


@pytest.mark.parametrize("ends", [("2027-04-20", "2027-08-20"), (None, None)])
def test_there_must_be_exactly_one_active_league(tmp_path, ends):
    write_league(tmp_path, "1.0", "2026-12-11", ends[0])
    write_league(tmp_path, "1.1", "2027-04-30", ends[1])
    with pytest.raises(RuntimeError, match="exactly one league"):
        active_league(tmp_path)


def test_game_version_is_the_latest_patch(tmp_path):
    write_league(tmp_path, "1.0", "2026-12-11", None, [
        {"version": "1.0.0c", "hotfix": 5, "date": "2026-12-18"}, {"version": "1.0.0b", "date": "2026-12-14"}])
    assert active_league(tmp_path).game_version == "1.0.0c Hotfix 5"


def test_project_leagues_are_valid():
    assert (active_league().folder / "campaign.json").is_file()


def test_pob_is_late_only_when_a_patch_came_after_it(tmp_path):
    write_league(tmp_path, "1.0", "2026-12-11", None, [{"version": "1.0.0c", "date": "2026-12-18"}])
    assert not active_league(tmp_path).pob_may_be_late
    edit(tmp_path / "1.0", patches=[{"version": "1.0.0d", "date": "2026-12-19"}])
    assert active_league(tmp_path).pob_may_be_late


def test_edit_keeps_the_other_fields(tmp_path):
    patch = {"version": "1.0.0c", "hotfix": 5, "date": "2026-12-18", "source": "https://example.com"}
    write_league(tmp_path, "1.0", "2026-12-11", None, [patch])
    edit(tmp_path / "1.0", pobCommit="def")
    x = active_league(tmp_path)
    assert (x.pob_commit, x.name, x.patches) == ("def", "League 1.0", [patch])


def test_new_league_needs_the_previous_one_closed(tmp_path):
    write_league(tmp_path, "1.0", "2026-12-11", None)
    with pytest.raises(RuntimeError, match="still running"):
        create("1.1", "Next", "2027-04-30", "1_1", tmp_path)
    edit(tmp_path / "1.0", end="2027-04-20")
    create("1.1", "Next", "2027-04-30", "1_1", tmp_path)
    x = active_league(tmp_path)
    assert (x.id, x.name, x.tree_version, x.pob_commit, x.game_version) == ("1.1", "Next", "1_1", "abc", "1.1")
    with pytest.raises(RuntimeError, match="Invalid league id"):
        create("../x", "Bad", "2027-04-30", "1_1", tmp_path)
