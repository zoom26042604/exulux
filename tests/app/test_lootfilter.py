"""Loot filter of a build, written in front of the filter the player uses."""
import json
import operator
import re

import pytest

from exulux.app import lootfilter
from exulux.league import active_league

STAGES = [{"label": "act 1", "from": 1, "to": 15, "bases": ["Felt Cap", "Sapphire Ring"], "runes": ["Lesser Iron Rune"]},
          {"label": "after the campaign", "from": 66, "to": None, "bases": ["Narrow Hood"], "runes": []}]


def test_each_act_has_its_bases_and_runes_while_its_area_level_lasts():
    text = lootfilter.blocks(STAGES)
    act1, white1, runes1 = (text.split("Show # Exulux: ")[i] for i in (2, 3, 1))
    assert "AreaLevel >= 1\n\tAreaLevel <= 15" in act1 and 'BaseType == "Felt Cap" "Sapphire Ring"' in act1
    assert "Rarity Magic Rare" in act1 and "Unique" not in act1 and "PlayAlertSound" in act1
    assert "Rarity Normal" in white1 and "PlayAlertSound" not in white1
    assert 'BaseType == "Lesser Iron Rune"' in runes1
    last = text.split("Show # Exulux: ")[-1]
    assert "AreaLevel >= 66" in last and "AreaLevel <=" not in last


def test_the_chosen_filter_follows_the_build_lines(tmp_path):
    (tmp_path / "OnlineFilters").mkdir()
    (tmp_path / "OnlineFilters" / "abc").write_text("#Online Item Filter\n#name:Leveling\nShow\n\tBaseType == \"Gold\"\n", encoding="utf-8")
    (tmp_path / "Mine.filter").write_text("Hide\n", encoding="utf-8")
    found = {b["name"]: b["id"] for b in lootfilter.bases(tmp_path)}
    assert set(found) == {"Leveling (website)", "Mine"}
    (tmp_path / "poe2_production_Config.ini").write_text("[UI]\nitem_filter=Mine\n", encoding="utf-8")
    assert lootfilter.bases(tmp_path)[0]["name"] == "Mine, in use"  # the one the game uses comes first
    out = lootfilter.write("Test", STAGES, found["Leveling (website)"], tmp_path).read_text(encoding="utf-8")
    assert out.index("Exulux: gear of act 1") < out.index('BaseType == "Gold"')
    assert "Exulux" not in {b["name"] for b in lootfilter.bases(tmp_path)}
    with pytest.raises(ValueError):
        lootfilter.write("Test", STAGES, "../outside.filter", tmp_path)
    with pytest.raises(ValueError):
        lootfilter.write("Test", STAGES, None, tmp_path / "missing")


NAMES = json.loads((active_league().folder / "loot.json").read_text(encoding="utf-8"))
OWN = [{"label": "act 1", "from": 1, "to": 15, "arms": ["Bows", "Quivers"], "defences": ["Evasion"], "gem": 1},
       {"label": "act 2", "from": 16, "to": 32, "arms": ["Bows", "Quivers"], "defences": ["Evasion"], "gem": 5},
       {"label": "after the campaign", "from": 66, "to": None, "arms": ["Bows"], "defences": ["Evasion/Energy Shield"], "gem": 14}]
FLASKS = {"Lesser Life Flask": 1, "Grand Life Flask": 16, "Ultimate Life Flask": 60}


def drop(text: str, **item) -> tuple[bool, list[str]]:
    """What the game would do with an item: the first block whose every condition holds decides."""
    item = {"AreaLevel": 10, "Rarity": "Normal", "Sockets": 0, "Quality": 0, "StackSize": 1, "GemLevel": 0, "UnidentifiedItemTier": 0, "Class": "", "BaseType": "",
            "BaseArmour": 0, "BaseEvasion": 0, "BaseEnergyShield": 0} | item
    compare = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}

    def holds(line: str) -> bool:
        key, _, rest = line.partition(" ")
        if key == "Rarity":
            return item[key] in rest.split()
        if key in ("Class", "BaseType"):
            names = re.findall('"([^"]+)"', rest)
            return item[key] in names if rest.startswith("==") else any(n in item[key] for n in names)
        sign, _, number = rest.rpartition(" ")
        return compare.get(sign, operator.eq)(item[key], int(number))
    for block in text.split("\n\n"):
        head, *lines = [x.strip() for x in block.split("\n") if not x.startswith("#")]
        acts = [x for x in lines if x.startswith(("Set", "Play", "Minimap"))]
        if all(holds(x) for x in lines if x not in acts):
            return head.startswith("Show"), acts
    raise AssertionError("no block")


def test_our_own_filter_shows_what_counts_and_hides_only_known_gear():
    text, looks = lootfilter.whole(OWN, NAMES, ["Breach Ring"], FLASKS), lootfilter.LOOKS
    assert drop(text, Class="Stackable Currency", BaseType="Divine Orb", AreaLevel=80) == (True, looks["great"])
    assert drop(text, Class="Stackable Currency", BaseType="Orb of Tomorrow", AreaLevel=80) == (True, looks["currency"])  # added by a patch
    assert drop(text, Class="Flails", BaseType="Iron Flail", AreaLevel=80) == (True, [])  # a class the filter does not know
    for area in (1, 20, 65, 80):
        assert drop(text, Class="Wands", BaseType="Bone Wand", Rarity="Unique", AreaLevel=area) == (True, looks["unique"])
        assert drop(text, Class="Rings", BaseType="Breach Ring", AreaLevel=area) == (True, looks["special"])
    assert drop(text, Class="Bows", BaseType="Shortbow", Rarity="Rare") == (True, looks["rare"])
    assert drop(text, Class="Wands", BaseType="Bone Wand", Rarity="Rare") == (True, looks["plain"])
    assert not drop(text, Class="Wands", BaseType="Bone Wand", Rarity="Rare", AreaLevel=80)[0]
    assert not drop(text, Class="Wands", BaseType="Bone Wand", AreaLevel=20)[0]
    assert drop(text, Class="Wands", BaseType="Bone Wand", AreaLevel=80, Sockets=2) == (True, looks["special"])


def test_our_own_filter_follows_the_acts():
    text, looks = lootfilter.whole(OWN, NAMES, [], FLASKS), lootfilter.LOOKS
    coat = {"Class": "Body Armours", "BaseType": "Coat", "Rarity": "Rare", "BaseEvasion": 40}
    assert drop(text, **coat)[1] == looks["rare"] and drop(text, **coat | {"BaseArmour": 40})[1] == looks["plain"]
    assert not drop(text, **coat, AreaLevel=80)[0] and drop(text, **coat, BaseEnergyShield=9, AreaLevel=80)[1] == looks["rare"]
    assert drop(text, Class="Life Flasks", BaseType="Lesser Life Flask")[0] and not drop(text, Class="Life Flasks", BaseType="Lesser Life Flask", AreaLevel=20)[0]
    gem = {"Class": "Uncut", "BaseType": "Uncut Skill Gem"}
    assert drop(text, **gem, GemLevel=3)[1] == looks["gem"] and drop(text, **gem, GemLevel=3, AreaLevel=20)[1] == looks["small"]
    assert "weapons and off hands for act 1 to act 2" in text  # the same wishes are written once


def test_our_own_filter_takes_the_place_of_another_one(tmp_path):
    out = lootfilter.write("Test", STAGES, lootfilter.OWN, tmp_path, rest="Show # rest").read_text(encoding="utf-8")
    assert out.index("gear of act 1") < out.index("Show # rest") and "a whole filter" in out
    assert "# TYPE:     0-SOFT" in out.split("\n\n")[0].split("\n")  # FilterBlade refuses it otherwise
    assert {"name", "label", "text", "border", "ground"} == set(lootfilter.looks()[0])


def test_the_filter_for_all_characters_takes_no_side(tmp_path, monkeypatch):
    text, looks = lootfilter.whole([s | {"arms": [], "defences": []} for s in OWN], NAMES, ["Breach Ring"], FLASKS, every=True), lootfilter.LOOKS
    for kind in ("Wands", "Bows", "Body Armours", "Talismans"):
        assert drop(text, Class=kind, Rarity="Rare")[1] == looks["rare"]
        assert drop(text, Class=kind, Rarity="Rare", AreaLevel=80)[1] == looks["plain"]
        assert drop(text, Class=kind, Rarity="Rare", AreaLevel=80, UnidentifiedItemTier=4)[1] == looks["rare"]
        assert drop(text, Class=kind, Rarity="Magic", AreaLevel=30)[0] and not drop(text, Class=kind, Rarity="Magic", AreaLevel=80)[0]
        assert not drop(text, Class=kind, AreaLevel=30)[0]
        assert drop(text, Class=kind, Rarity="Unique", AreaLevel=80)[1] == looks["unique"]
    assert drop(text, Class="Stackable Currency", BaseType="Divine Orb", AreaLevel=80)[1] == looks["great"]
    assert "build" not in text
    (tmp_path / "Exulux.filter").write_text("mine", encoding="utf-8")
    monkeypatch.setattr(lootfilter, "folder", lambda: tmp_path)
    file = lootfilter.save_general(lootfilter.general(text))
    assert file.name == "Exulux for all.filter" and "# TYPE:     0-SOFT" in file.read_text(encoding="utf-8").split("\n\n")[0].split("\n")
    assert (tmp_path / "Exulux.filter").read_text(encoding="utf-8") == "mine"
