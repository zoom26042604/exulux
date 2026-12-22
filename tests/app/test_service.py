"""The application from end to end, with PoB, a trial league and the web server."""
import base64
import dataclasses
import gzip
import json
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from exulux.app.campaign import Campaign
from exulux.app.server import make_server
from exulux.app.service import App
from exulux.app.store import Store
from exulux.builds.build_file import BuildFile
from exulux.builds.share_code import encode_pob_code
from exulux.league import active_league

SAMPLE = Path(__file__).parents[1] / "fixtures" / "builds" / "sample"
GLOVES = """Item Class: Gloves
Rarity: Rare
Blood Grip
Jewelled Gloves
--------
Item Level: 55
--------
+70 to maximum Life
+28% to Lightning Resistance"""


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("app")
    league = active_league()
    files = folder / "league"
    files.mkdir()
    (files / "campaign.json").write_text(json.dumps({"rewards": [
        {"id": "crow", "act": 1, "area": "Grounds", "who": "Crow", "points": 2}]}), encoding="utf-8")
    log = folder / "Client.txt"
    log.write_text("", encoding="utf-8")
    app = App(folder / "assets", Store(folder / "c.db"), dataclasses.replace(league, folder=files), log)
    yield app
    app.close()


@pytest.fixture(scope="module")
def goal(app):
    """Planned build, imported from a .build file."""
    return app.create("Goal", text=(SAMPLE / "early.build").read_text(encoding="utf-8"), plan=True)


@pytest.fixture
def id(app, goal):
    return app.create("Ada", "Druid", guide={"plan": goal})


def test_every_class_can_take_its_first_passives(app):
    """Two classes can share one start of the tree."""
    for name in app.tree.class_int_id:
        new = app.create(name, name)
        state = app.store.state(new)
        first = {n for start in app._starts_of(state) for n in app.links[start]
                 if n in app.sid and n not in app.starts and not app.sid[n].startswith("Ascendancy")}
        assert first, name
        app.take(new, [app.sid[min(first)]])
        app.refund(new, min(first))
        assert not app._taken(app.store.state(new))
        app.delete(new)


def test_new_character_gets_a_route_it_can_take(app, id):
    me = app.character(id)
    assert me["stage"]["class"] == "Druid" and not me["stage"]["ascendancy"] and me["points"]["earned"] == 0
    advice = app.advice(id)
    assert advice["target"]["name"] == "Goal" and advice["target"]["level"] > 1 and advice["route"]
    path = [n["sid"] for n in advice["route"][0]["path"]]
    app.take(id, path)
    assert app.character(id)["points"]["spent"] == len(path)
    app.refund(id, advice["route"][0]["path"][0]["id"])  # the rest of the path is no longer connected
    assert app.character(id)["points"]["spent"] == 0
    with pytest.raises(ValueError):
        app.take(id, path[-1:] if len(path) > 1 else ["nope"])


def test_suggestions_without_a_build_to_aim_for(app):
    lone = app.create("Lone", "Druid")
    app.update(lone, {"level": 20})
    steps = app.route(lone)["route"]
    assert steps and all(s["type"] == "Notable" and s["dps"] + s["ehp"] > 0 for s in steps)
    assert sum(len(s["path"]) for s in steps) <= 29  # the 19 free points, and 10 ahead
    app.take(lone, [n["sid"] for s in steps[:2] for n in s["path"]])  # in this order, every path is connected
    assert app.character(lone)["points"]["spent"] == sum(len(s["path"]) for s in steps[:2])


def test_modifiers_to_look_for_have_ranges_and_tiers(app, id):
    app.update(id, {"level": 40, "focus": "survival"})
    app.equip(id, "Gloves", GLOVES)
    gloves = app.gear(id)[0]
    assert gloves["low"]["score"] <= gloves["score"] <= gloves["high"]["score"]
    life = next(m for m in gloves["look"] if any("maximum Life" in line for line in m["tiers"][0]["lines"]))
    levels = [t["level"] for t in life["tiers"]]
    assert levels == sorted(levels, reverse=True) and [t["tier"] for t in life["tiers"]] == list(range(1, len(levels) + 1))
    best = life["tiers"][life["best"] - 1]
    assert best["level"] <= 40 < life["tiers"][life["best"] - 2]["level"]
    assert re.search(r"\(\d+-\d+\)", best["lines"][0]) and 0 < best["low"]["ehp"] < best["high"]["ehp"]


def test_item_is_compared_then_worn_and_undone(app, id):
    found = app.compare(id, GLOVES)
    assert [s["slot"] for s in found["slots"]] == ["Gloves"] and found["slots"][0]["ehp"] > 0
    with pytest.raises(ValueError):
        app.equip(id, "Helmet", GLOVES)
    before = app.character(id)["stage"]["stats"]["Life"]
    app.equip(id, "Gloves", GLOVES)
    me = app.character(id)
    assert me["stage"]["stats"]["Life"] > before
    assert [g["slot"] for g in app.gear(id)] == ["Gloves"]
    app.restore(id, me["history"][-1]["id"])
    assert app.character(id)["stage"]["stats"]["Life"] == before
    with pytest.raises(ValueError):
        app.compare(id, "hello")


DAGGER = """Item Class: Daggers
Rarity: Magic
Heated Glass Shank of Menace
--------
Physical Damage: 4-7
Fire Damage: 1-4 (fire)
Critical Hit Chance: 17.40% (augmented)
Attacks per Second: 1.85
--------
Item Level: 3
--------
{ Prefix Modifier "Heated" (Tier: 10) — Damage, Elemental, Fire, Attack }
Adds 1(1-2) to 4(3-5) Fire Damage
{ Suffix Modifier "of Menace" (Tier: 6) — Attack, Critical }
16(10-16)% increased Critical Hit Chance
"""


def test_a_weapon_can_go_in_the_second_set(app):
    id = app.create("Two sets", "Shadow")
    damage = lambda: app.character(id)["stage"]["stats"]["CombinedDPS"]
    compared = lambda: {s["slot"]: s for s in app.compare(id, DAGGER)["slots"]}
    bare, slots = damage(), compared()
    assert {"Weapon 1", "Weapon 1 Swap", "Weapon 2 Swap"} <= {*slots} <= {"Weapon 1", "Weapon 2", "Weapon 1 Swap", "Weapon 2 Swap"}
    # Nothing in the first set: Path of Building fights with the second, and the comparison says what the page will show
    app.equip(id, "Weapon 1 Swap", DAGGER)
    second = damage()
    assert second == pytest.approx(bare * (1 + slots["Weapon 1 Swap"]["dps"]), rel=.01) and second > bare
    strong = DAGGER.replace("Adds 1(1-2) to 4(3-5)", "Adds 50 to 90")
    first = {s["slot"]: s for s in app.compare(id, strong)["slots"]}["Weapon 1"]
    app.equip(id, "Weapon 1", strong)
    assert damage() == pytest.approx(second * (1 + first["dps"]), rel=.01) and first["dps"] > 1
    # A weapon in each set: the numbers are those of the first
    slots = compared()
    assert slots["Weapon 1 Swap"]["second"] and "dps" not in slots["Weapon 1 Swap"] and slots["Weapon 1"]["dps"] < 0
    worn = {i["slot"]: i["base"] for i in app.character(id)["stage"]["items"]}
    assert worn["Weapon 1"] == worn["Weapon 1 Swap"] == "Glass Shank"


def test_gems_and_settings_are_checked(app, id):
    app.skills(id, [{"name": "Entangle", "level": 3, "supports": ["Unleash"]}])
    assert app.character(id)["skills"] == [{"name": "Entangle", "level": 3, "supports": ["Unleash"]}]
    for bad in ([{"name": "Nope"}], [{"name": "Entangle", "level": 99}]):
        with pytest.raises(ValueError):
            app.skills(id, bad)
    for bad in ({"level": 0}, {"level": True}, {"focus": "x"}, {"guide": {"folder": "x"}}, {"guide": {"plan": 999}}, {"build": {}}, {"name": " "}):
        with pytest.raises((ValueError, LookupError)):
            app.update(id, bad)


def test_game_log_proposes_then_applies(app, id):
    log = app._default_log
    app.set_log(True)
    path = app.advice(id)["route"][0]["path"]
    other = next(s for s, n in app.tree.by_string_id.items() if n not in {p["id"] for p in path}
                 and not (app.links.get(n, set()) & (set(app.starts) | {p["id"] for p in path})))
    with log.open("a", encoding="utf-8") as f:
        for text in ["[SCENE] Set Source [Grounds]", ": You have received 2 Passive Skill Points.", ": Ada (Druid) is now level 9",
                     *(f"Successfully allocated passive skill id: {s}, name: X" for s in [*(p["sid"] for p in path), other])]:
            f.write(f"2026/12/19 12:00:00 1 a [INFO Client 1] {text}\n")
    live = app.live(id)
    changes = live["changes"]
    assert live["scene"] == "Grounds" and [r["id"] for r in live["here"]] == ["crow"]
    assert changes["level"] == 9 and {n["sid"] for n in changes["allocated"]} == {p["sid"] for p in path}
    app.apply_log(id, changes["end"], True, {}, changes["points"][0]["rewards"])
    me = app.character(id)
    assert (me["level"], me["points"]["earned"], me["points"]["spent"]) == (9, 10, len(path))
    assert app.live(id)["changes"] is None
    app.set_log(False)
    assert not app.live(id)["on"]


def test_import_code_and_export_for_the_game(app, id):
    app.equip(id, "Gloves", GLOVES)
    app.take(id, [n["sid"] for n in app.advice(id)["route"][0]["path"]])
    app.skills(id, [{"name": "Entangle", "level": 3, "supports": ["Unleash"]}])
    before = app.character(id)
    xml = app._thread.submit(lambda: (app._load(app.store.state(id)), app.engine.run("return build:SaveDB('code')"))[1]).result()
    other = app.create("Bob", "Witch")
    app.import_build(other, encode_pob_code(xml))
    after = app.character(other)
    assert after["stage"]["class"] == "Druid" and after["points"]["spent"] == before["points"]["spent"]
    assert after["stage"]["stats"]["Life"] == pytest.approx(before["stage"]["stats"]["Life"])
    assert [s["name"] for s in after["skills"]] == ["Entangle"]

    name, text = app.export(other)
    build = json.loads(text)
    assert name == "Bob.build" and "raw" not in text
    assert "+70 to maximum Life" in build["inventory_slots"][0]["additional_text"]
    app.import_build(id, text)  # the file can be read back
    assert app.character(id)["points"]["spent"] == before["points"]["spent"]
    with pytest.raises(ValueError):
        app.import_build(id, "not a code")


def test_server_is_local_only(app, id):
    server = make_server(app, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"

    def ask(path, body=None, **headers):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url + path, data, {k.replace("_", "-"): v for k, v in headers.items()})
        try:
            with urllib.request.urlopen(request) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    kind = {"Content_Type": "application/json"}
    try:
        assert ask("/")[0] == ask("/app.js")[0] == ask("/app.css")[0] == ask("/assets/tree.js")[0] == 200
        assert ask("/api/overview")[0] == 200
        assert ask("/api/overview", Host="evil.example")[0] == 403
        assert ask("/api/select", {"id": id}, **kind, Origin="https://evil.example")[0] == 403
        assert ask("/api/select", {"id": id}, Content_Type="text/plain")[0] == 403
        assert ask("/api/select", {"id": id}, **kind)[0] == 200
        assert ask("/api/character?id=999")[0] == 404
        assert ask("/api/update", {"id": id, "level": 500}, **kind)[0] == 400
        assert ask("/assets/..%2f..%2fc.db")[0] == 404
        assert ask("/centre/start")[0] == 200 and ask("/centre/nothing")[0] == 404 and ask("/api/quote?ascendancy=Oracle")[0] == 200
        assert ask(f"/app/files/character.build?id={id}")[0] == 200
    finally:
        server.shutdown()
        server.server_close()


def test_a_gem_is_advised_once_with_the_sockets_of_the_level(app, monkeypatch):
    """A build that changes supports act by act gives each skill one line: what it uses now, or else first."""
    gems = {name: gem for (name, support), gem in app.gem_ids.items() if not support}
    supports = [app.support_ids[n] for n in ("Fire Attunement", "Brutality I", "Heavy Swing", "Close Combat I")]
    entry = lambda name, low, high, n: {"id": gems[name], "support_skills": supports[:n], "level_interval": [low, high]}
    build = {"name": "Staged", "ascendancy": "", "passives": [], "inventory_slots": [], "skills": [
        entry("Boneshatter", 1, 32, 1), entry("Boneshatter", 33, 100, 4), entry("Rolling Slam", 1, 32, 4), entry("Rolling Slam", 33, 100, 4)]}
    monkeypatch.setattr(app, "_own_dps", lambda state, index: 5000)
    monkeypatch.setattr(app, "_fit", lambda skill, level, sockets: skill["support_skills"][:sockets])
    monkeypatch.setattr(app.campaign, "allows", lambda what, level: 4 if level > 100 else 2)
    state = {"level": 20, "build": {"skills": [{"id": gems["Boneshatter"], "support_skills": []}]}}
    advice = app._gem_advice(state, BuildFile.from_dict(build))
    assert [g["skill"] for g in advice] == ["Boneshatter", "Rolling Slam"]
    assert len(advice[0]["supports"]) == 1  # the supports of now, not those of level 33
    assert len(advice[1]["supports"]) == 2  # the damage of the first skill must not be read as a level


def test_planned_build_is_a_target_and_travels_in_a_copy(app, id):
    plan = app.create("Later", text=(SAMPLE / "late.build").read_text(encoding="utf-8"), plan=True)
    app.update(id, {"guide": {"plan": plan}})
    advice = app.advice(id)
    assert advice["target"]["name"] == "Later" and advice["route"]
    app.update(plan, {"level": 70})  # advice follows the target build
    assert app.advice(id)["target"]["level"] == 70
    with pytest.raises(ValueError):
        app.update(plan, {"guide": {"plan": plan}})
    before = {c["id"] for c in app.overview()["characters"]}
    text = app.backup()
    app.add_backup(text)  # already there: nothing more
    assert {c["id"] for c in app.overview()["characters"]} == before
    app.delete(plan)
    assert app.advice(id)["target"] is None
    app.add_backup(text)
    added = [c for c in app.overview()["characters"] if c["id"] not in before]
    assert {c["name"] for c in added} == {"Later"}
    with pytest.raises(ValueError):
        app.add_backup('{"builds": [{"id": 1}]}')


def test_how_to_play_is_kept_in_the_plan_and_computes_nothing_again(app, id, goal):
    first = app.goal(id, 0)
    assert first["play"] == {"packs": "", "rares": "", "bosses": "", "danger": ""} and first["named"]
    skill = first["named"][0]
    loads = app._loaded
    app.play(goal, {"packs": f"{skill}: on the pack\nThen move on", "bosses": " "})
    again = app.goal(id, 0)
    assert again["play"]["packs"] == f"{skill}: on the pack\nThen move on" and again["play"]["bosses"] == ""
    assert app._loaded is loads and again["stage"] == first["stage"]  # only text: nothing computed again
    with pytest.raises(ValueError):
        app.play(id, {"packs": "A character follows a plan, it has none of its own"})
    with pytest.raises(ValueError):
        app.play(goal, {"walls": "not a kind of fight"})


# Copied in game from items with no quality: the game then writes no quality line
CIRCLET = """Item Class: Helmets
Rarity: Magic
Hale Twig Circlet of the Cloud
--------
Energy Shield: 19
--------
Item Level: 2
--------
{ Prefix Modifier "Hale" (Tier: 10) \u2014 Life }
+10(10-19) to maximum Life
{ Suffix Modifier "of the Cloud" (Tier: 8) \u2014 Elemental, Lightning, Resistance }
+9(6-10)% to Lightning Resistance"""
GREATCLUB = """Item Class: Two Hand Maces
Rarity: Magic
Frosted Felled Greatclub of Menace
--------
Physical Damage: 11-15
Cold Damage: 2-5 (cold)
Critical Hit Chance: 5.60% (augmented)
Attacks per Second: 1.20
--------
Item Level: 2
--------
{ Prefix Modifier "Frosted" (Tier: 10) \u2014 Damage, Elemental, Cold, Attack }
Adds 2(2-3) to 5(4-6) Cold Damage
{ Suffix Modifier "of Menace" (Tier: 6) \u2014 Attack, Critical }
12(10-16)% increased Critical Hit Chance"""


def test_items_copied_in_game_show_the_values_of_the_game(app):
    warrior = app.create("Brute", "Warrior")
    app.equip(warrior, "Helmet", CIRCLET)
    app.equip(warrior, "Weapon 1", GREATCLUB)
    items = {i["slot"]: i for i in app.character(warrior)["stage"]["items"]}
    assert round(items["Helmet"]["defences"]["EnergyShield"]["value"]) == 19  # not 23, as with 20% quality
    w = items["Weapon 1"]["weapon"]
    assert [(d["kind"], round(d["min"]), round(d["max"])) for d in w["damage"]] == [("Physical", 11, 15), ("Cold", 2, 5)]
    assert round(w["crit"], 2) == 5.6 and w["critUp"] and round(w["aps"], 2) == 1.2 and not w["apsUp"]
    assert app.compare(warrior, CIRCLET)["item"]["defences"]["EnergyShield"]["value"] == 19
    assert items["Helmet"]["quality"] == 0
    app.reroll(warrior, "Helmet", {}, 20)  # quality entered by hand: the game's 20%
    helmet = next(i for i in app.character(warrior)["stage"]["items"] if i["slot"] == "Helmet")
    assert helmet["quality"] == 20 and round(helmet["defences"]["EnergyShield"]["value"]) == 23
    assert helmet["mods"][0]["line"] == "+10 to maximum Life"  # the modifiers stay as they were
    with pytest.raises(ValueError):
        app.reroll(warrior, "Helmet", {}, 99)
    app.delete(warrior)


def test_unique_keeps_its_modifiers(app, id):
    text = app.unique("Earthbound, Voltaic Staff")["text"]
    app.equip(id, "Weapon 1", text)
    mods = lambda: next(i for i in app.character(id)["stage"]["items"] if i["slot"] == "Weapon 1")["mods"]
    first = mods()[0]
    roll = first["rolls"][0]
    assert first["known"] and roll["min"] < roll["max"]
    app.reroll(id, "Weapon 1", {"1": [roll["max"]]})
    assert mods()[0]["rolls"][0]["value"] == roll["max"]
    with pytest.raises(ValueError):
        app.reroll(id, "Weapon 1", {"1": [roll["max"] + 1]})
    assert next(g for g in app.gear(id) if g["slot"] == "Weapon 1")["perfect"]
    # The game's advanced copy gives the ranges of a unique that PoB does not know
    found = app.compare(id, "Item Class: Staves\nRarity: Unique\nNot In Pob\nVoltaic Staff\n--------\n{ Unique Modifier }\n90(80-120)% increased Spell Damage")
    assert found["item"]["mods"][0]["line"] == "90% increased Spell Damage"
    assert found["item"]["mods"][0]["rolls"] == [{"value": 90, "min": 80, "max": 120}]


def test_characters_of_several_classes_live_side_by_side(app, id):
    other = app.create("Bolt", "Mercenary")
    found = {c["id"]: c for c in app.overview()["characters"]}
    assert (found[id]["class"], found[other]["class"]) == ("Druid", "Mercenary") and app.overview()["current"] == other
    app.select(id)
    assert app.overview()["current"] == id and app.character(other)["stage"]["class"] == "Mercenary"
    with pytest.raises(ValueError, match="Choose a class"):
        app.create("X", text='{"passives": []}')


def test_runes_change_the_numbers_and_stay_on_the_item(app, id):
    app.equip(id, "Gloves", GLOVES)
    worn = lambda: next(i for i in app.character(id)["stage"]["items"] if i["slot"] == "Gloves")
    assert worn()["sockets"]["count"] == 0 and worn()["sockets"]["limit"] > 0
    app.sockets(id, "Gloves", ["None"])
    assert worn()["sockets"]["runes"] == ["None"]
    found = app.runes(id, "Gloves", 1)
    assert [r["score"] for r in found] == sorted((r["score"] for r in found), reverse=True) and found[0]["score"] > 0
    life = next(r for r in found if r["name"] == "Body Rune")
    before = app.character(id)["stage"]["stats"]["Life"]
    app.sockets(id, "Gloves", ["Body Rune"])
    assert app.character(id)["stage"]["stats"]["Life"] > before and worn()["sockets"]["runes"] == ["Body Rune"]
    assert life["lines"][0] in worn()["implicits"]
    app.reroll(id, "Gloves", {"1": [75]})  # changing a value keeps the rune
    assert worn()["sockets"]["runes"] == ["Body Rune"] and worn()["mods"][0]["line"] == "+75 to maximum Life"
    for bad in (["Nope"], ["None"] * 9):
        with pytest.raises(ValueError):
            app.sockets(id, "Gloves", bad)
    with pytest.raises(ValueError):
        app.runes(id, "Gloves", 4)


def test_a_rune_without_a_recorded_socket_keeps_its_effect(app, id):
    """Some exports give the effect of a rune and not its socket: it used to go away with the first socket added."""
    worn = lambda: next(i for i in app.character(id)["stage"]["items"] if i["slot"] == "Gloves")
    text = "Rarity: RARE\nTest Grip\nLinen Wraps\nItem Level: 60\nImplicits: 1\n{enchant}{rune}%s\n+50 to maximum Life"
    app.equip(id, "Gloves", text % "+30 to maximum Life")
    assert worn()["sockets"]["runes"] == ["Lesser Body Rune"]
    app.sockets(id, "Gloves", ["Lesser Body Rune", "None"])
    assert worn()["implicits"].count("+30 to maximum Life") == 1 and worn()["sockets"]["count"] == 2
    app.equip(id, "Gloves", text % "+31 to maximum Life")  # no rune gives this value
    with pytest.raises(ValueError, match="would lose it"):
        app.sockets(id, "Gloves", ["None"])
    assert "+31 to maximum Life" in worn()["implicits"]


def test_runes_of_a_pasted_item_are_recognised(app, id):
    text = GLOVES.replace("--------\nItem Level: 55\n", "--------\nSockets: S\n--------\nItem Level: 55\n--------\n+30 to maximum Life (rune)\n")
    found = app.compare(id, text)["item"]
    assert found["sockets"]["runes"] == ["Lesser Body Rune"] and "+30 to maximum Life" in found["implicits"]


def test_advice_counts_the_part_of_the_skill_that_pays(app):
    """Boneshatter prepares with a strike and pays with a shockwave: the shockwave counts, unless the player says otherwise."""
    id = app.create("Combo", "Warrior")
    app.update(id, {"level": 40})
    app.equip(id, "Weapon 1", "Rarity: RARE\nMaul\nOak Greathammer\nAdds 20 to 34 Physical Damage")
    app.skills(id, [{"name": "Boneshatter", "supports": []}])
    skills = app.character(id)["skills"]
    now = app.bench(id, skills, 0)["now"]
    weak, strong = sorted(now["parts"], key=lambda p: p["dps"])
    assert now["part"] == strong["key"] and strong["label"] == "Shockwave" and strong["hit"] > 2 * weak["hit"]
    assert app.character(id)["stage"]["stats"]["CombinedDPS"] == pytest.approx(strong["dps"], rel=.001)
    app.skills(id, [{**skills[0], "part": weak["key"]}])
    assert app.character(id)["skills"][0]["part"] == weak["key"]
    assert app.character(id)["stage"]["stats"]["CombinedDPS"] == pytest.approx(weak["dps"], rel=.001)


def test_overgrown_plants_hit_harder(app):
    id = app.create("Plants", "Druid")
    app.update(id, {"level": 40, "enemy": "Pinnacle"})  # against weaker enemies, more damage also means stronger ailments
    app.skills(id, [{"name": "Thrashing Vines", "supports": []}])
    dry = app.character(id)["stage"]["stats"]["CombinedDPS"]
    app.update(id, {"conditions": ["PlantsOvergrown"]})
    assert app.character(id)["stage"]["stats"]["CombinedDPS"] == pytest.approx(dry * 1.5, rel=.01)


def test_jewel_in_a_socket_of_the_tree(app):
    id = app.create("Jewel", "Warrior")
    app.update(id, {"level": 70})
    path = app._thread.submit(lambda: (app._load(app.store.state(id)), app.advisor.path(15484))[1]).result()
    app.take(id, path)
    assert next(g for g in app.gear(id) if g["slot"] == "Jewel 15484")["empty"]
    life = app.character(id)["stage"]["stats"]["Life"]
    app.equip(id, "Jewel 15484", "Rarity: RARE\nGem\nRuby\n+50 to maximum Life")
    sheet = app.character(id)["stage"]
    assert sheet["stats"]["Life"] > life and [i["base"] for i in sheet["items"]] == ["Ruby"]
    assert "Jewel" not in app.export(id)[1].split("inventory_slots")[1]  # the game's file does not know them
    with pytest.raises(ValueError):
        app.equip(id, "Jewel 1", "Rarity: RARE\nGem\nRuby\n+50 to maximum Life")
    app.refund(id, 15484)
    assert app.character(id)["stage"]["items"] == []


def test_a_build_says_which_jewel_its_sockets_want(app):
    id = app.create("Jewels", "Warrior", plan=True)
    app.update(id, {"level": 70})
    path = app._thread.submit(lambda: (app._load(app.store.state(id)), app.advisor.path(15484))[1]).result()
    app.take(id, path[:-1])
    found = app.jewels(id)
    assert found["sockets"] == [] and all(len(j["path"]) <= 5 for j in found["near"])
    near = next(j for j in found["near"] if j["node"] == 15484)
    assert len(near["path"]) == 1 and near["base"] and near["mods"] and near["high"]["dps"] + near["high"]["ehp"] > 0
    app.take(id, path[-1:])
    found = app.jewels(id)
    assert [j["node"] for j in found["sockets"]] == [15484] and found["near"] == []
    app.equip(id, "Jewel 15484", "Rarity: RARE\nGem\nRuby\n+50 to maximum Life")
    assert app.jewels(id) == {"sockets": [], "near": []}
    assert app.jewels(app.create("Alone", "Warrior")) == {"sockets": [], "near": []}


def test_ascendancy_passives_are_suggested_without_a_target(app):
    id = app.create("Trial", "Warrior")
    app.update(id, {"level": 60})
    assert app.route(id)["ascendancy"] == []
    with pytest.raises(ValueError):
        app.update(id, {"ascendancy": "Ranger1"})
    app.update(id, {"ascendancy": "Warrior1"})
    steps = app.route(id)["ascendancy"]
    assert steps and sum(len(s["path"]) for s in steps) <= 8
    app.take(id, [n["sid"] for n in steps[0]["path"]])
    assert app.character(id)["points"]["ascendancy"] == len(steps[0]["path"])
    app.update(id, {"ascendancy": "Warrior2"})
    assert app.character(id)["points"]["ascendancy"] == 0


def test_weakest_modifier_is_the_one_to_reforge(app):
    id = app.create("Forge", "Warrior")
    app.equip(id, "Ring 1", "Rarity: RARE\nBand\nSapphire Ring\n+40 to maximum Life\n+12 to maximum Mana\n+20% to Fire Resistance")
    mark = lambda: next(g for g in app.gear(id) if g["slot"] == "Ring 1").get("mark")
    assert mark()["line"] == "+12 to maximum Mana"
    app.equip(id, "Ring 1", "Rarity: RARE\nBand\nSapphire Ring\n{fractured}+40 to maximum Life\n+12 to maximum Mana\n+20% to Fire Resistance")
    assert not mark()  # an item is reforged only once


def test_the_build_by_act_is_a_goal_even_without_any_gear(tmp_path):
    """Gear, passives and ascendancy of a target, cut down to what a character can have at the end of an act."""
    league = active_league()
    log = tmp_path / "Client.txt"
    log.write_text("", encoding="utf-8")
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), league, log)
    try:
        target = app.create("Goal", text=(SAMPLE / "early.build").read_text(encoding="utf-8"), plan=True)
        me = app.create("Ada", "Druid", guide={"plan": target})
        assert not app.character(me)["stage"]["items"]
        first, third, done = app.goal(me, 1), app.goal(me, 3), app.goal(me)
        assert first["level"] == 15 and first["level"] < third["level"] <= done["level"]
        assert first["stage"]["items"] and all(i["level"] <= 15 for i in first["stage"]["items"])
        taken = [{n["id"] for n in g["stage"]["nodes"]} for g in (first, third, done)]
        assert taken[0] < taken[1] <= taken[2]
        assert first["stage"]["stats"]["Life"] < third["stage"]["stats"]["Life"]
        found = [i for i in done["stage"]["items"] if i.get("trade")]
        assert found and all(i["trade"].startswith("https://www.pathofexile.com/trade2/search/poe2/") for i in found)
        query = json.loads(gzip.decompress(base64.urlsafe_b64decode(found[0]["trade"].rsplit("/", 1)[1])))
        assert query.get("name") or query["filters"]["type_filters"]["filters"]["category"]["option"] and query["stats"][0]["filters"]
        with pytest.raises(ValueError):
            app.goal(me, 9)
        assert app.goal(app.create("Bob", "Druid")) is None

        # Nothing chosen yet: the target says which ascendancy to show, and its first passive chooses it
        route = app.route(me)
        chosen = app.character(target)["stage"]["ascendancy"]
        assert app.character(me)["stage"]["ascendancy"] is None and app.character(me)["target"]["ascendancy"] == chosen
        if route["ascendancy"]:
            app.take(me, nodes=[n["sid"] for n in route["ascendancy"][0]["path"]])
            assert app.character(me)["stage"]["ascendancy"] == chosen
    finally:
        app.close()


def test_each_act_only_asks_for_what_can_drop_by_then(tmp_path):
    """Support sockets and levels, skills, Spirit and runes follow the area levels of the league."""
    league = active_league()
    log = tmp_path / "Client.txt"
    log.write_text("", encoding="utf-8")
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), league, log)
    try:
        plan = app.create("Plan", "Ranger", plan=True)
        app.update(plan, {"level": 65})
        app.skills(plan, [
            {"name": "Ice Shot", "level": None, "supports": ["Rapid Attacks II", "Elemental Armament II", "Freeze", "Cold Attunement"]},
            {"name": "Snipe", "level": None, "supports": ["Concentrated Area", "Cold Attunement", "Window of Opportunity II"]},
            {"name": "Herald of Ice", "level": None, "supports": []}, {"name": "Wind Dancer", "level": None, "supports": []}])
        acts = {n: {s["name"]: s["supports"] for s in app.goal(plan, n)["skills"]} for n in (1, 2, 4, 5)}
        assert "Ice Shot" not in acts[1]  # a tier 5 skill only drops in the last area of the act
        assert acts[1]["Snipe"] == ["Concentrated Area", "Cold Attunement"]  # two sockets
        assert "Wind Dancer" not in acts[2]  # the Spirit of act 1 pays for one persistent skill
        assert acts[2]["Ice Shot"] == ["Rapid Attacks I", "Elemental Armament II", "Freeze"]  # third socket, and the version that drops
        assert len(acts[2]["Snipe"]) == 2  # the main skill gets the first orb
        assert len(acts[4]["Ice Shot"]) == 4 and acts[4]["Snipe"][-1] == "Window of Opportunity I"
        assert acts[5]["Snipe"][-1] == "Window of Opportunity II"
        skills = {s["name"]: s for s in app.goal(plan, 2)["skills"]}
        assert skills["Ice Shot"]["from"] >= 14 and skills["Ice Shot"]["key"] and not skills["Herald of Ice"]["key"]
        assert app.goal(plan, 2)["keys"] == 8
        offered = {s["name"] for s in app.supports(plan, app.character(plan)["skills"], 0)}
        assert "Rapid Attacks I" in offered or "Heavy Projectiles I" in offered
        assert not offered & {"Poison I", "Bleed I", "Pin II"}  # retired in 1.0
    finally:
        app.close()


def test_each_act_only_asks_for_gear_found_without_trading(tmp_path):
    """No base of the Atlas, no base of the last levels of the act, and few good modifiers. The complete build keeps its own."""
    log = tmp_path / "Client.txt"
    log.write_text("", encoding="utf-8")
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), active_league(), log)
    try:
        plan = app.create("Plan", "Ranger", plan=True)
        app.update(plan, {"level": 90})
        life = ["+60 to maximum Life", "+30% to Fire Resistance", "+30% to Cold Resistance", "+30% to Lightning Resistance"]
        for slot, base, lines in (("Ring 1", "Biostatic Ring", life), ("Ring 2", "Sapphire Ring", life), ("Amulet", "Corona Amulet", life),
                                  ("Belt", "Forking Belt", life), ("Boots", "Rawhide Boots", [*life, "20% increased Movement Speed"])):
            app.equip(plan, slot, "\n".join(["Rarity: RARE", "Test", base, "Item Level: 80", *lines]))
        for act, most in ((1, 2), (3, 3), (6, 4)):
            items = {i["slot"]: i for i in app.goal(plan, act)["stage"]["items"]}
            assert not {i["base"] for i in items.values()} & {"Biostatic Ring", "Corona Amulet", "Forking Belt"}
            assert items["Ring 2"]["base"] == "Sapphire Ring"
            assert all(1 <= len(i["mods"]) <= most for i in items.values())
            assert any("Movement Speed" in m["line"] for m in items["Boots"]["mods"])
        assert {"Biostatic Ring", "Corona Amulet", "Forking Belt"} <= {i["base"] for i in app.goal(plan)["stage"]["items"]}
    finally:
        app.close()


def test_skill_gems_of_an_act_are_no_higher_than_the_uncut_gems_that_drop(tmp_path):
    league = active_league()
    log = tmp_path / "Client.txt"
    log.write_text("", encoding="utf-8")
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), league, log)
    try:
        target = app.create("Goal", text=(SAMPLE / "early.build").read_text(encoding="utf-8"), plan=True)
        first = app.goal(target, 1)
        cap = app.campaign.allows("skillTier", app.campaign.reach(1))
        levels = [s[0]["level"] for s in first["stage"]["skills"]]
        assert levels and max(levels) <= cap and first["gemLevel"]["level"] <= cap
    finally:
        app.close()


def test_a_league_without_drop_levels_sets_no_limit():
    campaign = Campaign([])
    assert campaign.allows("supportSockets", 1) >= 5 and campaign.found_from("supportTier", 5) == 1


def test_an_item_written_as_text_keeps_the_line_of_its_base(app, id):
    """A ring gets its resistance and an armour shows its defences, even when only the modifiers were written."""
    app.equip(id, "Ring 1", "Rarity: RARE\nTest Loop\nSapphire Ring\nItem Level: 40\n+30 to maximum Life")
    app.equip(id, "Helmet", "Rarity: RARE\nTest Cap\nFelt Cap\nItem Level: 40\n+30 to maximum Life")
    items = {i["slot"]: i for i in app.character(id)["stage"]["items"]}
    assert items["Ring 1"]["implicits"] == ["+25% to Cold Resistance"]
    assert items["Helmet"]["defences"]["Evasion"]["value"] > 0


def test_the_enemy_changes_the_numbers(app):
    """A pinnacle boss resists more than a boss of the campaign."""
    id = app.create("Enemy", "Druid")
    app.update(id, {"level": 40})
    app.skills(id, [{"name": "Thrashing Vines", "supports": []}])
    boss = app.character(id)["stage"]["stats"]["CombinedDPS"]
    app.update(id, {"enemy": "Pinnacle"})
    assert app.character(id)["enemy"] == "Pinnacle"
    assert app.character(id)["stage"]["stats"]["CombinedDPS"] < boss



def test_every_combat_condition_is_an_option_of_pob():
    """Conditions of PoB are ticked by name: a name PoB does not know would change nothing, silently."""
    from exulux.app.character import CONDITIONS
    from exulux.paths import POB_SRC
    options = (POB_SRC / "Modules" / "ConfigOptions.lua").read_text(encoding="utf-8")
    for name in CONDITIONS:
        if name.startswith(("condition", "use")):
            assert f'var = "{name}"' in options, name


def test_full_rage_adds_its_damage(app):
    """PoB counts no Rage unless told: a build that keeps its Rage up says so."""
    id = app.create("Rage", "Warrior")
    app.update(id, {"level": 40})
    app.skills(id, [{"name": "Boneshatter", "supports": []}])
    app.equip(id, "Weapon 1", "Rarity: NORMAL\nFelled Greatclub")
    app.equip(id, "Amulet", "Rarity: RARE\nRage Charm\nGold Amulet\nGain 5 Rage on Melee Hit")
    dry = app.character(id)["stage"]["stats"]["CombinedDPS"]
    app.update(id, {"conditions": ["RageFull"]})
    assert app.character(id)["stage"]["stats"]["CombinedDPS"] > dry * 1.1


def test_a_skill_with_other_supports_in_early_acts_stays_the_main_skill(tmp_path):
    """The same gem in two entries, one per part of the campaign, keeps its place: the main skill gets the extra socket."""
    league = active_league()
    log = tmp_path / "Client.txt"
    log.write_text("", encoding="utf-8")
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), league, log)
    try:
        plan = app.create("Plan", "Ranger", plan=True)
        app.update(plan, {"level": 65})
        app.skills(plan, [
            {"name": "Ice Shot", "level": None, "supports": ["Elemental Armament II", "Freeze", "Cold Attunement", "Concentrated Area"]},
            {"name": "Snipe", "level": None, "supports": ["Concentrated Area", "Cold Attunement", "Window of Opportunity II"]}])
        state = app.store.state(plan)
        first, second = state["build"]["skills"]
        early = second | {"level_interval": [1, 53]}
        late = second | {"level_interval": [54, 100]}
        state["build"]["skills"] = [first, early, late]
        app.store.save(plan, state, "Stages")
        acts = [s["name"] for s in app.goal(plan, 4)["skills"]]
        assert acts[0] == "Ice Shot" and len(app.goal(plan, 4)["skills"][0]["supports"]) == 4
    finally:
        app.close()


def test_gems_page_works_with_a_gem_path_of_building_no_longer_has(app):
    """A patch can remove a gem that a character still has: the others can be tried and changed all the same."""
    old = app.create("Old gems", text=(SAMPLE / "late.build").read_text(encoding="utf-8"), plan=True)
    skills = app.character(old)["skills"]
    assert any("SupportGemImaginary" in s["supports"] for s in skills)
    assert app.bench(old, skills, 0)["now"]["dps"] > 0
    app.skills(old, [skills[0] | {"level": 12}, *skills[1:]])
    after = app.character(old)["skills"]
    assert after[0]["level"] == 12 and [s["supports"] for s in after] == [s["supports"] for s in skills]
    with pytest.raises(ValueError, match="does not have"):
        app.bench(old, [skills[0] | {"supports": ["Never heard of it"]}], 0)


def test_a_gem_with_other_supports_later_is_used_from_its_first_entry(app):
    gem = next(gem for (name, support), gem in app.gem_ids.items() if name == "Boneshatter" and not support)
    support = app.support_ids["Brutality I"]
    id = app.create("Staged gem", "Warrior", plan=True)
    state = app.store.state(id) | {"level": 65}
    state["build"]["skills"] = [{"id": gem, "support_skills": [], "level_interval": [1, 32]}, {"id": gem, "support_skills": [support], "level_interval": [33, 100]}]
    app.store.save(id, state, "Staged")
    assert [s["from"] for s in app.goal(id)["skills"]] == [1]
    app.delete(id)


def test_the_size_of_the_interface_is_kept_within_its_limits(app):
    assert app.overview()["size"] == 85
    app.resize(100)
    assert app.overview()["size"] == 100
    for wrong in (60, 140, "100", None, True):
        with pytest.raises(ValueError):
            app.resize(wrong)
    assert app.overview()["size"] == 100
