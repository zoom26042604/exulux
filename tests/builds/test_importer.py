"""Accuracy of the `.build` import: what PoB receives must match the build described."""
import json

import pytest

from exulux.builds.build_file import BuildFile, parse_gem_text
from exulux.builds.importer import game_text, load_into_engine, to_pob_xml
from exulux.paths import ROOT

SAMPLE = ROOT / "tests/fixtures/builds/sample"
EARLY, LATE = SAMPLE / "early.build", SAMPLE / "late.build"


def test_buildfile_maps_to_known_tree_nodes(tree):
    xml, warnings = to_pob_xml(BuildFile.load(LATE), tree)
    assert 'className="Druid"' in xml and 'ascendClassName="Oracle"' in xml
    assert f'treeVersion="{tree.version}"' in xml
    assert not [w for w in warnings if "passive" in w]


def test_trailing_attribute_list_is_not_allocated():
    # Mobalytics adds attribute nodes outside the allocated tree at the end of the file.
    b = BuildFile.load(LATE)
    assert len(b.passives) == 111  # 103 passives + 8 of the ascendancy
    assert "dexterity46" not in b.passives and "strength8" in b.passives


@pytest.mark.parametrize("path", [EARLY, LATE], ids=lambda p: p.stem)
def test_build_tree_fits_in_points_available(engine, tree, path):
    load_into_engine(engine, BuildFile.load(path), tree)
    used = engine.run("return (build.spec:CountAllocNodes())")
    quest = engine.run("return build.maxWeaponSets")
    extra = engine.stats(["ExtraPoints"]).get("ExtraPoints", 0)
    assert used <= engine.info()["level"] - 1 + quest + extra


def test_unspecified_attributes_go_to_requirements(engine, tree):
    warnings = load_into_engine(engine, BuildFile.load(LATE), tree)
    s = engine.stats()
    for a in ("Str", "Dex", "Int"):
        # A requirement out of reach (jewels and runes missing from the .build) must be reported.
        assert s[a] >= s.get(f"Req{a}", 0) or any(f"not met: {a} " in w for w in warnings)
    assert s["Str"] >= s["ReqStr"] and s["Dex"] >= s.get("ReqDex", 0)
    assert any("Attribute choices" in w for w in warnings)


def edited_build(tmp_path, **by_passive) -> BuildFile:
    """Reference build with fields added to some passives."""
    d = json.loads(LATE.read_text(encoding="utf-8"))
    for p in d["passives"]:
        p.update(by_passive.get(p["id"], {}))
    f = tmp_path / "t.build"
    f.write_text(json.dumps(d), encoding="utf-8")
    return BuildFile.load(f)


def test_explicit_attribute_choice_is_respected(engine, tree, tmp_path):
    b = edited_build(tmp_path, intelligence34={"additional_text": "Allocate Strength"})
    load_into_engine(engine, b, tree, level=96)
    node = tree.by_string_id["intelligence34"]
    assert engine.run(f"return build.spec.allocNodes[{node}].dn") == "Strength"


def test_weapon_set_passives(engine, tree, tmp_path):
    b = edited_build(tmp_path, mana17={"weapon_set": 2}, mana_regeneration18={"weapon_set": 1})
    load_into_engine(engine, b, tree, level=96)
    mode = lambda sid: engine.run(f"return build.spec.allocNodes[{tree.by_string_id[sid]}].allocMode")
    assert (mode("mana17"), mode("mana_regeneration18"), mode("energy_shield_and_armour1")) == (2, 1, 0)


def test_campaign_context_follows_level(engine, tree):
    b = BuildFile.load(EARLY)
    load_into_engine(engine, b, tree, level=10)
    assert engine.run("return build.configTab.input.resistancePenalty") == 0
    assert engine.run("return build.skillsTab.socketGroupList[1].gemList[1].level") < 10
    assert engine.stats(["Spirit"]).get("Spirit", 0) < 30  # the King in the Mists comes at the end of act 1
    load_into_engine(engine, b, tree, level=95)
    assert engine.run("return build.configTab.input.resistancePenalty") == -60
    assert "+30 to Spirit" in engine.run("return build.configTab.input.customMods")
    assert engine.run("return build.skillsTab.socketGroupList[1].gemList[1].level") == 20


def test_gem_text():
    assert parse_gem_text("Level 12, 15% Quality") == (12, 15)
    assert parse_gem_text("Level 7") == (7, 0)
    assert parse_gem_text("free note") == (None, 0)


def test_unknown_gem_is_reported(engine, tree):
    warnings = load_into_engine(engine, BuildFile.load(LATE), tree)
    assert any("SupportGemImaginary" in w for w in warnings)


def test_real_character_uses_its_own_level_and_rewards(engine, tree, tmp_path):
    f = tmp_path / "me.build"
    f.write_text(LATE.read_text(encoding="utf-8"), encoding="utf-8")
    load_into_engine(engine, BuildFile.load(f), tree, level=59)
    guessed = engine.stats(["Spirit", "FireResist"])
    character = {"level": 59, "resistancePenalty": -50, "questRewards": ["+7 to Spirit"]}
    (tmp_path / "me.character.json").write_text(json.dumps(character), encoding="utf-8")
    load_into_engine(engine, BuildFile.load(f), tree)
    assert engine.info()["level"] == 59
    assert engine.stats(["Spirit"])["Spirit"] == guessed["Spirit"] - 60 + 7  # the guessed rewards are removed


def test_unique_unknown_to_pob_is_read_from_its_text(engine, tree, tmp_path):
    d = json.loads(LATE.read_text(encoding="utf-8"))
    d["inventory_slots"] = [{"inventory_id": "Helm1", "slot_x": 0, "unique_name": "Imaginary Crown",
                             "additional_text": "Heavy Crown\nQuality: 0\nImplicits: 0\n1. +28 to Armour\n2. 17% increased Armour and Energy Shield"}]
    f = tmp_path / "u.build"
    f.write_text(json.dumps(d), encoding="utf-8")
    warnings = load_into_engine(engine, BuildFile.load(f), tree)
    assert not [w for w in warnings if "not found" in w]
    item = engine.run("local i = build.itemsTab.items[build.itemsTab.slots.Helmet.selItemId] "
                      "return i.title .. '|' .. i.rarity .. '|' .. i.armourData.Armour")
    assert item == "Imaginary Crown|UNIQUE|146"  # (97 + 28) x 1.17, as in the game: quality left at 0


def test_a_rarity_written_twice_is_not_taken_for_the_name():
    assert game_text("Rarity: UNIQUE\nRarity: UNIQUE\nPlaguefinger\nGauze Wraps") == "Rarity: UNIQUE\nPlaguefinger\nGauze Wraps"
