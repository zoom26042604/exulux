"""Parts of the application that do not need PoB: storage, campaign, game log."""

import sqlite3
from contextlib import closing

import pytest

from exulux.app import character as char
from exulux.app import game_log
from exulux.app.campaign import Campaign
from exulux.app.store import VERSION, Store
from exulux.league import all_leagues

CAMPAIGN = Campaign([
    {"id": "crow", "act": 1, "area": "Grounds", "who": "Crow", "points": 2},
    {"id": "lute", "act": 1, "area": "Farm", "who": "Lute", "turnIn": "Town", "points": 2},
    {"id": "relic", "act": 2, "area": "Valley", "who": "Relic", "options": [["+5 to Strength"], ["+5 to Dexterity"]]},
    {"id": "candle", "act": 1, "area": "Manor", "who": "Candle", "mods": ["+20 to maximum Life"]},
])


def line(text):
    return f"2026/12/19 12:00:00 123456 abcdef [INFO Client 42] {text}\n"


def test_store_keeps_history_and_goes_back(tmp_path):
    store = Store(tmp_path / "db" / "c.db")
    state = char.new("Ada", "Druid")
    id = store.create("1.0", state, "Created")
    store.save(id, state | {"level": 2}, "Level 2")
    history = store.history(id)
    assert [(h["what"], h["level"]) for h in history] == [("Level 2", 2), ("Created", 1)]
    assert store.past_state(id, history[1]["id"])[0]["level"] == 1
    assert store.characters("1.0") == [{"id": id, "name": "Ada"}] and store.characters("1.1") == []
    store.delete(id)
    assert store.history(id) == []
    with pytest.raises(LookupError):
        store.state(id)


def _format(file, new=None):
    with closing(sqlite3.connect(file)) as db:
        if new is not None:
            db.execute(f"PRAGMA user_version = {new}")
        return db.execute("PRAGMA user_version").fetchone()[0]


def test_characters_saved_before_the_format_had_a_number_are_kept(tmp_path):
    file = tmp_path / "c.db"
    id = Store(file).create("1.0", char.new("Ada", "Druid"), "Created")
    _format(file, 0)  # as every version up to 1.7.1 left it
    assert Store(file).state(id)["name"] == "Ada"
    assert _format(file) == VERSION


def test_characters_of_a_newer_exulux_are_left_alone(tmp_path):
    file = tmp_path / "c.db"
    Store(file)
    _format(file, VERSION + 1)
    before = file.read_bytes()
    with pytest.raises(RuntimeError, match="newer version of Exulux"):
        Store(file)
    assert file.read_bytes() == before


def test_settings(tmp_path):
    store = Store(tmp_path / "c.db")
    assert store.get("x", 3) == 3
    store.set("x", {"a": 1})
    store.set("x", {"a": 2})
    assert store.get("x") == {"a": 2}


def test_campaign_counts_points_mods_and_choices():
    quests = {"crow": True, "relic": 0, "candle": True}
    assert CAMPAIGN.points(quests) == 2
    assert CAMPAIGN.mods(quests) == ["+5 to Strength", "+20 to maximum Life"]
    assert [r["id"] for r in CAMPAIGN.missing(quests)] == ["lute"]


@pytest.mark.parametrize("id, value", [("crow", 0), ("crow", 1), ("relic", True), ("relic", 2), ("nope", True)])
def test_campaign_refuses_impossible_choices(id, value):
    with pytest.raises(ValueError):
        CAMPAIGN.check(id, value)


def test_points_are_matched_by_zone():
    assert CAMPAIGN.points_from({}, "Grounds", 2) == ["crow"]
    assert CAMPAIGN.points_from({}, "Town", 2) == ["lute"]
    assert CAMPAIGN.points_from({}, "Elsewhere", 2) == ["crow", "lute"]
    assert CAMPAIGN.points_from({"crow": True, "lute": True}, "Town", 2) == []


def test_log_reads_game_lines_and_ignores_chat(tmp_path):
    file = tmp_path / "Client.txt"
    file.write_text("".join(map(line, [
        'Generating level 12 area "G1_4" with seed 1', "[SCENE] Set Source [(null)]", "[SCENE] Set Source [Act 1]",
        "[SCENE] Set Source [Hunting Grounds]", ": You have received 2 Passive Skill Points.",
        ": You have received 2 Weapon Set Passive Skill Points.",
        "Successfully allocated passive skill id: a1, name: Attribute", "Successfully allocated passive skill id: b2, name: B",
        "Successfully unallocated passive skill id: b2, name: B", ": Ada (Oracle) is now level 13",
        "#Bob: You have received 2 Passive Skill Points.", "$Bob: Ada (Oracle) is now level 99"])), encoding="utf-8")
    found = game_log.read(file)
    assert (found.scene, found.scene_level, found.levels) == ("Hunting Grounds", 12, {"Ada": 13})
    assert (found.allocated, found.refunded, found.points) == (["a1"], ["b2"], [("Hunting Grounds", 2)])
    assert found.end == file.stat().st_size


def test_log_resumes_where_it_stopped(tmp_path):
    file = tmp_path / "Client.txt"
    file.write_bytes(line(": Ada (Oracle) is now level 2").encode())
    end = game_log.read(file).end
    with file.open("ab") as f:
        f.write(line(": Ada (Oracle) is now level 3").encode() + b"2026/12/19 ligne en cours")
    found = game_log.read(file, end)
    assert found.levels == {"Ada": 3} and found.end < file.stat().st_size
    assert game_log.read(file, 0, stop=end).levels == {"Ada": 2}
    file.write_bytes(line(": Ada (Oracle) is now level 4").encode())  # log created again by the game
    assert game_log.read(file, 10_000).levels == {"Ada": 4}


def test_only_connected_passives_are_kept():
    links = {1: {2}, 2: {1, 3}, 3: {2}, 8: {9}, 9: {8}}
    assert char.connected({1}, [3, 2, 8, 9], links) == [2, 3]


@pytest.mark.parametrize("name, levels, level", [
    ("Nangnastr", {"nángnástr": 10}, 10), ("NÁNGNÁSTR", {"nángnástr": 10}, 10), ("Nángnástr", {"na\u0301ngna\u0301str": 10}, 10),
    ("Bjorn", {"Bjørn": 5}, 5), ("Ada", {"Ádá": 40, "ada": 7}, 7), ("Ádá", {"Ada": 7, "ÁDÁ": 40}, 40), ("Ada", {"Bob": 9}, None), ("Ada", {}, None)])
def test_level_is_found_whatever_the_accents_of_the_name(name, levels, level):
    assert game_log.level_of(name, levels) == level


def test_equip_replaces_the_same_slot_only():
    state = char.new("Ada", "Druid")
    char.equip(state, "Ring 1", "first")
    char.equip(state, "Ring 2", "second")
    char.equip(state, "Ring 1", "third")
    assert sorted(e["raw"] for e in state["build"]["inventory_slots"]) == ["second", "third"]
    char.equip(state, "Ring 2", None)
    assert [e["raw"] for e in state["build"]["inventory_slots"]] == ["third"]
    with pytest.raises(ValueError):
        char.equip(state, "Third hand", "x")


def test_campaign_rewards_have_their_own_id():
    for league in all_leagues():
        campaign = Campaign.load(league)
        assert len(campaign.by_id) == len(campaign.rewards)
