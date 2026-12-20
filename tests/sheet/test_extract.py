import json

import pytest
from PIL import Image

from exulux.builds.build_file import BuildFile
from exulux.builds.importer import load_into_engine
from exulux.paths import ROOT
from exulux.sheet import extract
from exulux.sheet.art import GameArt
from exulux.sheet.assets import FRAMES, add_pictures, write_art, write_assets


@pytest.fixture(scope="module")
def late(engine, tree):
    build = BuildFile.load(ROOT / "tests/fixtures/builds/sample/late.build")
    return extract.loaded(engine, build, load_into_engine(engine, build, tree))


def test_sheet_has_stats_gems_and_passives(late):
    assert late["stats"]["Life"] > 0 and late["skills"] and late["nodes"]
    assert (late["class"], late["ascendancy"]) == ("Druid", "Oracle")


def test_item_missing_from_pob_is_shown_and_flagged(late):
    weapon = next(i for i in late["items"] if i["slot"] == "Weapon 1")
    assert weapon["name"] == "Imaginary Relic" and weapon["missing"]
    assert any("Imaginary Relic" in n for n in late["notes"])


def test_pictures_exist(engine, tree, late, tmp_path):
    icons = write_assets(tmp_path, engine, tree)
    add_pictures(late, icons, GameArt(tmp_path / "items"))
    nodes = json.loads((tmp_path / "tree.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip(";"))["nodes"]
    icons_of = [n[7] for n in nodes.values()]
    assert len(icons_of) > 1000 and sum(i >= 0 for i in icons_of) > .95 * len(icons_of)  # passives not taken have a picture too
    for n in late["nodes"]:
        assert str(n["id"]) in nodes
        assert Image.open(tmp_path / "icons" / n["icon"]).size[0] >= 64
    assert (tmp_path / "art" / write_art("Oracle", "Druid", tmp_path, icons)).is_file()
    assert all((tmp_path / "frames" / f"{f}.webp").is_file() for f in FRAMES)
