"""Fidélité de l'import `.build` : ce que PoB reçoit doit correspondre au build décrit."""
import json

import pytest

from poe2_builder.builds.build_file import BuildFile, parse_gem_text
from poe2_builder.builds.importer import load_into_engine, to_pob_xml
from poe2_builder.league import active_league
from poe2_builder.paths import ROOT
from poe2_builder.pob.tree import TreeIndex

SAMPLE = ROOT / "tests/fixtures/builds/sample"
EARLY, LATE = SAMPLE / "early.build", SAMPLE / "late.build"
LEAGUE_BUILDS = sorted(active_league().builds.rglob("*.build"))


def test_buildfile_maps_to_known_tree_nodes(tree):
    xml, warnings = to_pob_xml(BuildFile.load(LATE), tree)
    assert 'className="Druid"' in xml and 'ascendClassName="Oracle"' in xml
    assert f'treeVersion="{tree.version}"' in xml
    assert not [w for w in warnings if "passif" in w]


def test_trailing_attribute_list_is_not_allocated():
    # Mobalytics ajoute en fin de fichier des nœuds d'attribut hors de l'arbre alloué.
    b = BuildFile.load(LATE)
    assert len(b.passives) == 128  # 120 passifs + 8 d'ascendance
    assert "strength7" not in b.passives and "strength95" in b.passives


@pytest.mark.parametrize("path", LEAGUE_BUILDS, ids=lambda p: p.stem)
def test_league_build_tree_fits_in_points_available(engine, path):
    load_into_engine(engine, BuildFile.load(path), TreeIndex())
    used = engine.run("return (build.spec:CountAllocNodes())")
    quest = engine.run("return build.maxWeaponSets")
    extra = engine.stats(["ExtraPoints"]).get("ExtraPoints", 0)
    assert used <= engine.info()["level"] - 1 + quest + extra


def test_unspecified_attributes_go_to_requirements(engine, tree):
    warnings = load_into_engine(engine, BuildFile.load(LATE), tree)
    s = engine.stats()
    for a in ("Str", "Dex", "Int"):
        # Un prérequis hors d'atteinte (joyaux et runes absents du .build) doit être signalé.
        assert s[a] >= s[f"Req{a}"] or any(f"non atteint : {a} " in w for w in warnings)
    assert s["Str"] >= s["ReqStr"] and s["Dex"] >= s["ReqDex"]
    assert any("Choix d'attribut" in w for w in warnings)


def edited_build(tmp_path, **by_passive) -> BuildFile:
    """Build de référence avec des champs ajoutés sur certains passifs."""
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
    b = edited_build(tmp_path, spells6={"weapon_set": 2}, oracle_strength_spell3={"weapon_set": 1})
    load_into_engine(engine, b, tree, level=96)
    mode = lambda sid: engine.run(f"return build.spec.allocNodes[{tree.by_string_id[sid]}].allocMode")
    assert (mode("spells6"), mode("oracle_strength_spell3"), mode("energy_shield36")) == (2, 1, 0)


def test_campaign_context_follows_level(engine, tree):
    b = BuildFile.load(EARLY)
    load_into_engine(engine, b, tree, level=10)
    assert engine.run("return build.configTab.input.resistancePenalty") == 0
    assert engine.run("return build.skillsTab.socketGroupList[1].gemList[1].level") < 10
    assert engine.run('return build.configTab.input["questAct 3Azak BogIgnagduk"]') is False
    load_into_engine(engine, b, tree, level=95)
    assert engine.run("return build.configTab.input.resistancePenalty") == -60
    assert engine.run("return build.skillsTab.socketGroupList[1].gemList[1].level") == 20


def test_gem_text():
    assert parse_gem_text("Level 12, 15% Quality") == (12, 15)
    assert parse_gem_text("Level 7") == (7, 0)
    assert parse_gem_text("note libre") == (None, 0)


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
    assert engine.stats(["Spirit"])["Spirit"] == guessed["Spirit"] - 60 + 7  # les récompenses devinées sont retirées


def test_unique_unknown_to_pob_is_read_from_its_text(engine, tree, tmp_path):
    d = json.loads(LATE.read_text(encoding="utf-8"))
    d["inventory_slots"] = [{"inventory_id": "Helm1", "slot_x": 0, "unique_name": "Imaginary Crown",
                             "additional_text": "Heavy Crown\nQuality: 0\nImplicits: 0\n1. +28 to Armour\n2. 17% increased Armour and Energy Shield"}]
    f = tmp_path / "u.build"
    f.write_text(json.dumps(d), encoding="utf-8")
    warnings = load_into_engine(engine, BuildFile.load(f), tree)
    assert not [w for w in warnings if "introuvable" in w]
    item = engine.run("local i = build.itemsTab.items[build.itemsTab.slots.Helmet.selItemId] "
                      "return i.title .. '|' .. i.rarity .. '|' .. i.armourData.Armour")
    assert item == "Imaginary Crown|UNIQUE|146"  # (97 + 28) x 1,17, comme en jeu : qualité laissée à 0
