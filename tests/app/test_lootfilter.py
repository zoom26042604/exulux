"""Loot filter of a build, written in front of the filter the player uses."""
import pytest

from exulux.app import lootfilter

STAGES = [{"label": "act 1", "from": 1, "to": 15, "bases": ["Felt Cap", "Sapphire Ring"], "runes": ["Lesser Iron Rune"]},
          {"label": "after the campaign", "from": 66, "to": None, "bases": ["Narrow Hood"], "runes": []}]


def test_each_act_has_its_bases_and_runes_while_its_area_level_lasts():
    text = lootfilter.blocks(STAGES)
    act1, white1, runes1 = (text.split("Show # Exulux: ")[i] for i in (2, 3, 1))
    assert "AreaLevel >= 1\n\tAreaLevel <= 15" in act1 and 'BaseType == "Felt Cap" "Sapphire Ring"' in act1
    assert "Rarity Magic Rare Unique" in act1 and "PlayAlertSound" in act1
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
