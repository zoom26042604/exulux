import copy
import json
import math
import re

import pytest
from PIL import Image

from exulux.app.campaign import Campaign
from exulux.app.workshop import Workshop
from exulux.builds.build_file import BuildFile
from exulux.builds.importer import load_into_engine
from exulux.league import active_league
from exulux.paths import ROOT
from exulux.sheet import extract
from exulux.sheet.art import GameArt
from exulux.sheet.assets import (
    FRAMES,
    add_pictures,
    write_art,
    write_assets,
    write_every_picture,
)
from exulux.sheet.centre import Centre


@pytest.fixture(scope="module")
def late(engine, tree):
    build = BuildFile.load(ROOT / "tests/fixtures/builds/sample/late.build")
    return extract.loaded(engine, build, load_into_engine(engine, build, tree))


def test_sheet_has_stats_gems_and_passives(late):
    assert late["stats"]["Life"] > 0 and late["skills"] and late["nodes"]
    assert (late["class"], late["ascendancy"]) == ("Druid", "Oracle")


def test_sheet_gives_the_maximum_of_each_resistance(late):
    for k in ("FireResist", "ColdResist", "LightningResist", "ChaosResist"):
        assert 75 <= late["stats"][k + "Max"] <= 90 and late["stats"][k] <= late["stats"][k + "Max"]


def test_item_missing_from_pob_is_shown_and_flagged(late):
    weapon = next(i for i in late["items"] if i["slot"] == "Weapon 1")
    assert weapon["name"] == "Imaginary Relic" and weapon["missing"]
    assert any("Imaginary Relic" in n for n in late["notes"])


def test_centre_of_the_tree_is_the_one_of_the_game(engine, tree, tmp_path):
    icons = write_assets(tmp_path, engine, tree)
    data = json.loads((tmp_path / "tree.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip(";"))
    centre, nodes = Centre(tmp_path, icons, tree), data["nodes"]
    assert data["centre"] == json.loads(json.dumps(centre.data))
    assert {a for _, a in tree.ascendancies.values()} <= {*centre.data["discs"]}
    held = {n[5] for n in nodes.values()} & {*centre.data["discs"]}
    assert len(held) > 20
    for n in nodes.values():
        if n[5] in held:
            x, y, _ = centre.data["discs"][n[5]]
            assert math.hypot(n[0] - x, n[1] - y) < 1500, n  # on the artwork
    assert len(centre.data["rewards"]) > 10
    assert all(1 <= act <= 6 and re.search(r"\d", " ".join(nodes[i][4])) for i, (_, act) in centre.data["rewards"].items())
    assert len(centre.data["clusters"]) > 100 and all(kind < centre.data["art"]["count"] for *_, kind in centre.data["clusters"])
    # Each permanent reward that is not a passive point has its medallion, and the number the game writes over each of its options
    rewards = copy.deepcopy(Campaign.load(active_league()).rewards)
    centre.place(rewards)
    missing = []
    for r in rewards:
        if r.get("points"):
            assert "node" not in r
            continue
        if "node" not in r:
            missing.append(r["id"])
            continue
        assert centre.data["rewards"][str(r["node"])][1] == r["act"], r["id"]
        assert sorted(r.get("order", [])) == [*range(len(r.get("options", [])))], r["id"]
    assert len(missing) < 2 and not any(r.get("options") for r in rewards if r["id"] in missing), missing  # the tree lacks the one of the library of act 5
    assert next(r for r in rewards if r["id"] == "king-in-the-mists")["node"] != next(r for r in rewards if r["id"] == "ignagduk")["node"]  # both give Spirit
    assert not centre.folder.exists()  # nothing is drawn before it is asked for
    assert all(Image.open(centre.picture(p)).size[0] > 80 for p in ("ring", "ring-lit", "start", "rewards", "clusters", "numbers", "oracle"))
    frames = Image.open(centre.picture("oracle-frames")).convert("RGBA")
    assert all(frames.crop((x * 216, y * 216, (x + 1) * 216, (y + 1) * 216)).getbbox() for x in range(3) for y in range(2))
    drawn = centre.picture("ring").stat().st_mtime_ns
    assert centre.picture("ring").stat().st_mtime_ns == drawn
    assert centre.picture("nothing") is None and centre.picture("nothing-frames") is None


def test_pictures_exist(engine, tree, late, tmp_path):
    icons = write_assets(tmp_path, engine, tree)
    add_pictures(late, icons, GameArt(tmp_path / "items"))
    nodes = json.loads((tmp_path / "tree.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip(";"))["nodes"]
    icons_of = [n[7] for n in nodes.values()]
    assert len(icons_of) > 1000 and sum(i >= 0 for i in icons_of) > .95 * len(icons_of)  # passives not taken have a picture too
    for n in late["nodes"]:
        assert str(n["id"]) in nodes
        assert Image.open(tmp_path / "icons" / n["icon"]).size[0] >= 64
    file = tmp_path / "art" / write_art("Oracle", "Druid", tmp_path, icons)
    written = file.stat().st_mtime_ns
    assert write_art("Oracle", "Druid", tmp_path, icons) == file.name and file.stat().st_mtime_ns == written  # not again at each start
    assert all((tmp_path / "frames" / f"{f}.webp").is_file() for f in FRAMES)


@pytest.fixture(scope="module")
def ready(engine, tree, tmp_path_factory):
    out = tmp_path_factory.mktemp("ready") / "pictures"
    write_every_picture(out, engine, tree)
    return out


def test_installed_program_shows_the_same_pictures_without_the_originals(engine, tree, late, ready, tmp_path, monkeypatch):
    monkeypatch.setattr("exulux.paths.READY", ready)
    monkeypatch.setattr("exulux.sheet.icons.layer", None)  # reading an original would fail
    icons = write_assets(tmp_path, engine, tree)
    centre = Centre(tmp_path, icons, tree)
    sources = {n["icon"] for n in tree.nodes.values() if n.get("icon") in icons.sources} | {g["icon"] for g in Workshop(engine).gems() if g.get("icon") in icons.sources}
    assert len(sources) > 1000 and all((ready / "icons" / icons.get(n)).is_file() for n in sources)
    assert all((ready / "art" / write_art(a, c, tmp_path, icons)).is_file() for c, a in tree.ascendancies.values())
    assert all(centre.picture(p).is_relative_to(ready) for p in ("ring", "clusters", "oracle", "oracle-frames"))
    data = json.loads((tmp_path / "tree.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip(";"))
    assert (ready / "icons" / data["icons"]["file"]).is_file()
    assert not [f for f in tmp_path.rglob("*") if f.suffix in (".webp", ".png")]  # nothing is written twice
    assert not (ready / "tree.js").exists()
