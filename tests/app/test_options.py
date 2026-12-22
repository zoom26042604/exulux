"""What a player can choose besides the build: uniques as good as the gear to aim for, a rare in the place of a unique, and extra skills."""
import json
from pathlib import Path

import pytest

from exulux.app.service import App
from exulux.app.store import Store
from exulux.league import active_league

LATE = Path(__file__).parents[1] / "fixtures" / "builds" / "sample" / "late.build"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("options")
    app = App(folder / "assets", Store(folder / "c.db"), log=folder / "none.txt")
    yield app
    app.close()


@pytest.fixture(scope="module")
def plan(app):
    return app.create("Late", text=LATE.read_text(encoding="utf-8"), plan=True)


@pytest.fixture(scope="module")
def ranger(app):
    """A bow build with weak gear, so uniques are easy to like."""
    id = app.create("Bow", "Ranger", plan=True)
    app.update(id, {"level": 65})
    app.equip(id, "Weapon 1", "Rarity: RARE\nTest Bow\nWarden Bow\nItem Level: 60\nAdds 10 to 20 Physical Damage")
    app.equip(id, "Boots", "Rarity: RARE\nTest Boots\nRawhide Boots\nItem Level: 60\n10% increased Movement Speed")
    app.skills(id, [{"name": "Lightning Arrow", "level": None, "supports": []}])
    return id


def test_uniques_offered_can_be_worn_and_found_by_then(app, ranger):
    known = {u["name"]: u for u in app.item_bank["uniques"]}
    kinds = {b["name"]: b["type"] for b in app.item_bank["bases"]}
    for act in (1, 0):
        level, found = app.goal(ranger, act)["level"], app.goal_uniques(ranger, act)["uniques"]
        assert found
        for slot, list_ in found.items():
            aimed = next(i for i in app.goal(ranger, act)["stage"]["items"] if i["slot"] == slot)
            assert 0 < len(list_) <= 2 and aimed["name"] not in [u["name"] for u in list_]
            for u in list_:
                assert max(u["dps"], u["ehp"], u["speed"]) >= 0.05  # it must bring something
                assert u["level"] <= level and u["base"] and u["lines"] and "No longer" not in (u["source"] or "")
                assert not (act and "Drops from" in (u["source"] or "")), "bosses of the endgame"
                assert known[u["name"]]["type"] == kinds[aimed["base"]]  # its skills need this kind of weapon


def test_a_unique_that_makes_you_faster_is_offered(app, ranger):
    boots = app.goal_uniques(ranger, 1)["uniques"]["Boots"]
    assert max(u["speed"] for u in boots) >= 0.1


@pytest.mark.parametrize("line, offered", [("Inevitable Critical Hits", False), ("Your Critical Hit Chance is Lucky", False), ("5% increased Attack Speed", True)])
def test_a_unique_that_cancels_what_the_build_relies_on_is_left_out(app, line, offered):
    """Path of Building does not read "Your Critical Hit Chance cannot be Rerolled": it would count the critical hits and the bonus of the gloves."""
    id = app.create(line, "Ranger", plan=True)
    app.update(id, {"level": 65})
    app.equip(id, "Weapon 1", "Rarity: RARE\nTest Bow\nWarden Bow\nItem Level: 60\nAdds 10 to 20 Physical Damage\n+10% to Critical Hit Chance")
    app.equip(id, "Gloves", "Rarity: RARE\nTest Gloves\nLinen Wraps\nItem Level: 60\n+10 to maximum Life")
    app.equip(id, "Amulet", f"Rarity: RARE\nTest Amulet\nAmber Amulet\nItem Level: 60\n{line}")
    app.skills(id, [{"name": "Lightning Arrow", "level": None, "supports": []}])

    def names():
        app._load(app._stage_state(app._plan(app.store.state(id)), 0))
        return [u["name"] for u in app.workshop.alternatives("Gloves", 65, False, "", 0.5)]
    assert ("Maligaro's Virtuosity" in app._ask(names)) == offered


@pytest.mark.parametrize("line, cancelled", [("Inevitable Critical Hits", True), ("+20 to maximum Life", False)])
def test_a_unique_the_player_asks_about_is_shown_without_a_false_gain(app, line, cancelled):
    id = app.create(f"Asked {line}", "Ranger", plan=True)
    app.update(id, {"level": 65})
    app.equip(id, "Weapon 1", "Rarity: RARE\nTest Bow\nWarden Bow\nItem Level: 60\nAdds 10 to 20 Physical Damage\n+10% to Critical Hit Chance")
    app.equip(id, "Amulet", f"Rarity: RARE\nTest Amulet\nAmber Amulet\nItem Level: 60\n{line}")
    app.skills(id, [{"name": "Lightning Arrow", "level": None, "supports": []}])
    key = next(u["key"] for u in app.item_bank["uniques"] if u["name"] == "Maligaro's Virtuosity")

    listed = next(u for u in app.uniques(id, "Gloves") if u["key"] == key)
    pasted = next(s for s in app.compare(id, app.unique(key)["text"])["slots"] if s["slot"] == "Gloves")
    for found in (listed, pasted):
        assert ("cancels" in found) == cancelled
        assert ("dps" in found) != cancelled
    assert bool(pasted["changes"]) != cancelled


def test_what_pob_does_not_count_on_a_unique_is_said(app):
    lines = app._ask(app.workshop.uncounted, "Hiltless")
    assert any("Blood-Soaked" in x for x in lines)
    assert not app._ask(app.workshop.uncounted, "Seven-League Step")


def test_a_unique_of_the_build_has_a_rare_in_its_place(app):
    id = app.create("Unique", "Ranger", plan=True)
    app.update(id, {"level": 65})
    app.equip(id, "Weapon 1", app.unique(next(u["key"] for u in app.item_bank["uniques"] if u["name"] == "Windripper"))["text"])
    app.skills(id, [{"name": "Lightning Arrow", "level": None, "supports": []}])
    rare = app.goal_uniques(id, 0)["rares"]["Weapon 1"]
    assert rare["base"] and 4 <= len(rare["lines"]) <= 7
    assert {b["name"]: b["type"] for b in app.item_bank["bases"]}[rare["base"]] == "Bow"
    assert app.goal(id, 0)["stage"]["items"][0]["rarity"] == "UNIQUE"  # the build itself does not change


def test_extra_skills_are_outside_the_build_and_usable(app, ranger, plan):
    for id in (ranger, plan):
        for act in (2, 0):
            own = {s["name"] for s in app.goal(id, act)["skills"]}
            found = app.extras(id, act)
            assert found["extras"] and not own & {x["skill"] for x in found["extras"]}
            for x in found["extras"]:
                assert x["level"] <= app.goal(id, act)["level"] and x["why"] and x["how"]


def test_a_talisman_goes_in_the_second_weapon_set(app, ranger):
    pounce = next(x for x in app.extras(ranger, 0)["extras"] if x["skill"] == "Pounce")
    assert pounce["weapon"] == "Talisman" and pounce["swap"]
    assert set(pounce["lacks"]) <= {"Str", "Dex", "Int"} and all(v > 0 for v in pounce["lacks"].values())


def test_only_the_curse_that_helps_most_is_offered(app, ranger):
    curses = [x for x in app.extras(ranger, 0)["extras"] if x.get("dps")]
    assert len(curses) <= 1 and all(x["dps"] >= 0.02 for x in curses)


def test_extra_skills_of_the_league_exist(app):
    data = json.loads((active_league().folder / "extras.json").read_text(encoding="utf-8"))
    types = {b["type"] for b in app.item_bank["bases"]}
    for x in data["skills"]:
        assert ("skill", x["skill"]) in app.gem_bank, x["skill"]
        assert x["for"] in ("speed", "bosses", "safety") and x["source"].startswith(("https://", "Path of Building"))
        assert x.get("needs", "Shield") in types


def test_a_planned_build_counts_the_resistance_penalty_of_the_campaign(app, plan, ranger):
    acts = {a["act"]: a["penalty"] for a in app.campaign.acts}
    assert app.goal(ranger, 0)["penalty"] == -60  # the campaign is over, like its rewards
    assert app.character(ranger)["stage"]["stats"]["FireResist"] < 0
    old = app.create("Saved before", copy_of=ranger, plan=True)
    app.update(old, {"penalty": 0})  # as every planned build used to be saved
    assert {act: app.goal(old, act)["penalty"] for act in acts} == acts
    assert app.goal(old, 0)["penalty"] == 0  # the settings of a build stay the player's
    app.update(old, {"level": 30})
    assert app.goal(old, 6)["penalty"] == acts[2]  # a build that stops in act 2 does not go further
    app.delete(old)
    new = app.create("Mine", "Ranger")
    assert app.store.state(new)["penalty"] == 0
    app.delete(new)
