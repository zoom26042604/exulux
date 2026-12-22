"""Workshop: trying gems and items, the road of the campaign, and reading text from a screenshot."""
import json
from pathlib import Path

import pytest

from exulux.app import screenshot
from exulux.app.campaign import Campaign
from exulux.app.service import App
from exulux.app.store import Store
from exulux.league import active_league

SAMPLE = Path(__file__).parents[1] / "fixtures" / "builds" / "sample"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("workshop")
    app = App(folder / "assets", Store(folder / "c.db"), log=folder / "none.txt")
    yield app
    app.close()


@pytest.fixture(scope="module")
def plan(app):
    return app.create("Goal", text=(SAMPLE / "late.build").read_text(encoding="utf-8"), plan=True)


def spark(*supports):
    return [{"name": "Spark", "level": 10, "supports": list(supports)}]


def test_supports_are_ranked_and_nothing_is_saved(app, plan):
    before = app.character(plan)["skills"]
    found = app.supports(plan, spark(), 0)
    names = [s["name"] for s in found]
    assert "Elemental Penetration" in names and "Heavy Swing" not in names
    assert [s["score"] for s in found] == sorted((s["score"] for s in found), reverse=True)
    best = found[0]
    tried = app.bench(plan, spark(best["name"]), 0)["now"]
    assert tried["dps"] == pytest.approx(app.bench(plan, spark(), 0)["now"]["dps"] * (1 + best["dps"]), rel=.01)
    assert app.bench(plan, spark("Heavy Swing"), 0)["now"]["misfit"] == ["Heavy Swing"]
    assert app.character(plan)["skills"] == before
    with pytest.raises(ValueError):
        app.bench(plan, spark(), 3)


def test_uniques_of_a_slot_are_tried(app, plan):
    found = app.uniques(plan, "Gloves")
    known = {u["key"]: u for u in app.bank()["uniques"]}
    assert len(found) > 10 and {known[u["key"]]["type"] for u in found} == {"Gloves"}
    with pytest.raises(ValueError):
        app.uniques(plan, "Pocket")


def test_forged_item_follows_the_rules_of_the_game(app, plan):
    start = app.forge(plan, "Gloves", "Jewelled Gloves", [], 60)
    prefixes = [s for s in start["series"] if s["kind"] == "Prefix" and s.get("best")]
    ids = []
    for s in prefixes:
        if s["group"] not in {g for g, _ in ids}:
            ids.append((s["group"], s["tiers"][s["best"] - 1]["id"]))
    three = app.forge(plan, "Gloves", "Jewelled Gloves", [i for _, i in ids[:3]], 60)
    assert len(three["found"]["item"]["mods"]) >= 3 and three["found"]["slots"][0]["slot"] == "Gloves"
    life = next(s for s in start["series"] if s["label"] == ["+# to maximum Life"])
    for wrong in ([i for _, i in ids[:4]], [life["tiers"][-1]["id"], life["tiers"][-2]["id"]], ["nope"]):
        with pytest.raises(ValueError):
            app.forge(plan, "Gloves", "Jewelled Gloves", wrong, 60)
    with pytest.raises(ValueError):  # this tier needs a higher item level
        app.forge(plan, "Gloves", "Jewelled Gloves", [life["tiers"][0]["id"]], 2)


def test_road_spreads_the_build_over_the_acts(app, plan):
    road = app.road(plan)
    path = [n for a in road["acts"] for p in a["build"]["passives"] for n in p["path"]]
    assert len(path) == len(set(path)) and len(path) > 50
    spent = 0
    for act in road["acts"]:
        spent += sum(p["cost"] for p in act["build"]["passives"])
        assert spent <= act["build"]["points"]
    step = road["acts"][0]["steps"][0]["id"]
    app.step(plan, step, True)
    assert app.road(plan)["done"] == [step]
    app.step(plan, step, False)
    assert app.road(plan)["done"] == []
    with pytest.raises(ValueError):
        app.step(plan, "nope", True)
    empty = app.create("New", "Witch")  # neither gems nor a build to aim for
    assert app.road(empty)["name"] is None and "build" not in app.road(empty)["acts"][0]


def test_campaign_file_is_consistent():
    campaign = Campaign.load(active_league())
    used = [s["reward"] for a in campaign.acts for s in a["steps"] if "reward" in s]
    assert len(used) == len(set(used)) and set(used) <= set(campaign.by_id)
    for act in campaign.acts:
        assert all(campaign.by_id[s["reward"]]["act"] == act["act"] for s in act["steps"] if "reward" in s)
        assert len({s["id"] for s in act["steps"]}) == len(act["steps"])


def test_text_of_a_screenshot_becomes_an_item(app, plan):
    mods, bank = screenshot.Wordings(app._mod_lines()), app.bank()
    bases = [b["name"] for b in bank["bases"]]
    rare = screenshot.read_item(["noise 22", "BLOOD GRIP", "Jewelled Gloves", "Energy Shield: 61", "+84 to maxirnum Life", "+3l% to Fire Resistance",
                                 "74"], bank["uniques"], bases, mods)
    assert rare["text"].split("\n") == ["Rarity: RARE", "Blood Grip", "Jewelled Gloves", "+84 to maximum Life", "+31% to Fire Resistance"]
    assert app.compare(plan, rare["text"])["slots"][0]["slot"] == "Gloves"
    unique = screenshot.read_item(["Foxshade", "Quilted Vest", "+104 to Evasion Rating"], bank["uniques"], bases, mods)
    assert "+104 to Evasion Rating" in unique["text"] and len(unique["doubt"]) == 3  # lines not read keep average values
    assert screenshot.read_item(["nothing here"], bank["uniques"], bases, mods) is None


def test_gem_names_of_a_screenshot():
    found = screenshot.read_gems(["SKILLS", "Spark", "Level 12", "Elernental Penetration", "Orb of Storms Level 11"],
                                 {"Spark", "Orb of Storms"}, {"Elemental Penetration"})
    assert found == [{"name": "Spark", "supports": ["Elemental Penetration"]}, {"name": "Orb of Storms", "supports": []}]


def test_bank_can_be_sent(app):
    bank = json.loads(json.dumps(app.bank()))
    assert len(bank["gems"]) > 1000 and len(bank["uniques"]) > 400 and len(bank["bases"]) > 1000


@pytest.mark.parametrize("name, gem", [("Spark", "Spark"), ("Ember Fusillade", "EmberFusillade"), ("Lightning Bolt", "LightningBolt"), ("Decompose", "CorpseCloud")])
def test_a_skill_is_not_the_one_a_unique_triggers_under_the_same_name(app, name, gem):
    id = app.create(name, "Sorceress")
    app.skills(id, [{"name": name, "level": 5, "supports": []}])
    assert app.store.state(id)["build"]["skills"][0]["id"] == f"Metadata/Items/Gems/SkillGem{gem}"
    assert "Trigger" not in app.character(id)["gems"][name]["tags"]


def test_boss_of_a_zone_is_found_even_when_the_zone_is_in_several_parts(app):
    assert app.areas[4, "Arastas"]["bosses"] == ["Torvian, Hand of the Saviour"]
    assert app.areas[2, "The Halani Gates"]["bosses"] == ["Jamanra, the Risen King"]


def test_icons_of_supports_are_read_or_left_out(app, monkeypatch, tmp_path):
    from PIL import Image
    file = tmp_path / "known.png"
    Image.new("RGBA", (64, 64), "red").save(file)
    monkeypatch.setattr(app.pictures, "get", lambda kind, name: str(file) if name == "Known" else None)
    assert list(app._icons(["Known", "Missing"])) == [str(file)]
