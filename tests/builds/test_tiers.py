import json

import pytest

from poe2_builder.builds.tiers import TIERS_LUA


@pytest.fixture(scope="module")
def tiers(engine):
    engine.g.newBuild()
    engine.run(TIERS_LUA)
    ask = engine.run("""local json = require "dkjson"
      return function(text) local i = new("Item"):Item(text); local t, r = poe2_tiers(i, i.explicitModLines), {}
        for k, l in ipairs(i.explicitModLines) do r[l.line] = t[k] or false end
        return json.encode(r) end""")
    return lambda base, *mods: json.loads(ask("\n".join(["Rarity: RARE", "Test", base, *mods])))


def found(result):
    return [(a["tier"], a["of"], a["range"]) for a in result["mods"]]


def test_t1_is_the_best_tier(tiers):
    r = tiers("Amethyst Ring", "+41% to Fire Resistance", "+11% to Cold Resistance")
    assert found(r["+41% to Fire Resistance"]) == [(1, 8, "+(41-45)% to Fire Resistance")]
    low = r["+11% to Cold Resistance"]["mods"][0]
    assert (low["tier"], low["best"], low["bestLevel"]) == (7, "+(41-45)% to Cold Resistance", 82)


def test_number_of_tiers_depends_on_the_item(tiers):
    line = "+120 to maximum Life"
    assert found(tiers("Amethyst Ring", line)[line]) == [(1, 8, "+(120-139) to maximum Life")]
    assert found(tiers("Sacramental Robe", line)[line]) == [(6, 13, "+(120-139) to maximum Life")]


def test_value_made_of_a_simple_and_a_hybrid_modifier(tiers):
    r = tiers("Sacramental Robe", "+26 to maximum Energy Shield", "+80 to maximum Energy Shield", "140% increased Energy Shield")
    assert found(r["140% increased Energy Shield"]) == [(1, 8, "(101-110)% increased Energy Shield"), (1, 6, "(39-42)% increased Energy Shield")]
    assert r["+26 to maximum Energy Shield"]["mods"][0]["hybrid"]


def test_value_above_what_the_slot_can_roll(tiers):
    r = tiers("Ancestral Tiara", "+33 to maximum Mana", "140% increased Energy Shield")
    assert r["140% increased Energy Shield"]["above"]["range"] == "(92-100)% increased Energy Shield"
    assert r["+33 to maximum Mana"]["mods"][0]["tier"] == 1  # moitié d'un hybride, pas un T8 de mana


def test_unknown_line_has_no_tier(tiers):
    assert tiers("Amethyst Ring", "Something nobody knows")["Something nobody knows"] is False
