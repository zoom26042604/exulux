import re

from exulux.app import vendor

POOL = ["+(10-15)% to Fire Resistance", "+(10-15)% to Cold Resistance", "-(5-10)% to Fire Resistance",
        "+(10-15)% to Fire Resistance while on Low Life", "+(20-30) to maximum Life", "+(20-30) to maximum Mana",
        "(10-20)% increased maximum Life", "Minions have +(10-15)% to Cold Resistance"]
CLASSES = ["Ring", "Amulet", "Belt", "Boots", "Body Armour", "Bow", "Staff", "Spear", "Shield"]


def lights(text: str, line: str) -> bool:
    """As the game reads it: every quoted term must match the item's text, without case."""
    return all(re.search(t, line, re.I) for t in re.findall(r'"([^"]*)"', text))


def item(rarity, cls, mod):
    return f"Item Class: {cls}\nRarity: {rarity}\n{mod}"


def test_the_search_lights_up_what_the_build_wants_and_nothing_else():
    items = [{"class": "Ring", "slot": "Ring 1", "mods": [{"line": "+12% to Fire Resistance"}, {"line": "+25 to maximum Life"}]},
             {"class": "Boots", "slot": "Boots", "mods": [{"line": "+28 to maximum Life"}]}]
    r = vendor.search(items, CLASSES, POOL)
    assert len(r["text"]) <= vendor.LIMIT and not r["missed"]
    assert lights(r["text"], item("Rare", "Rings", "+14% to Fire Resistance"))
    assert lights(r["text"], item("Magic", "Boots", "+30 to maximum Life"))
    assert not lights(r["text"], item("Rare", "Rings", "+14% to Cold Resistance"))
    assert not lights(r["text"], item("Rare", "Rings", "+30 to maximum Mana"))
    assert not lights(r["text"], item("Rare", "Rings", "15% increased maximum Life"))
    assert not lights(r["text"], item("Rare", "Bows", "+30 to maximum Life"))  # not a kind of item the build wears
    assert not lights(r["text"], item("Normal", "Rings", "+30 to maximum Life"))


def test_class_names_are_cut_where_no_other_class_starts_the_same():
    assert vendor.classes(["Boots", "Body Armour", "Staff", "Spear"], CLASSES) == ["boo", "bod", "st", "sp"]


def test_weapons_have_their_own_search():
    items = [{"class": "Bow", "slot": "Weapon 1", "mods": [{"line": "+12% to Cold Resistance"}]},
             {"class": "Ring", "slot": "Ring 1", "mods": [{"line": "+12% to Fire Resistance"}]}]
    labels = [s["label"] for s in vendor.searches(items, CLASSES, POOL)]
    assert labels == ["Weapons", "Armour and jewellery"]
