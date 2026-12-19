import json
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from poe2_builder.league import active_league
from poe2_builder.paths import ROOT
from poe2_builder.site import generate


def read_js(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip(";"))


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    generate(replace(active_league(), tree_version="1_0", builds=ROOT / "tests/fixtures/builds"), out)
    return out


@pytest.fixture(scope="module")
def build(site):
    return read_js(site / "sample" / "data.js")


def test_page_has_every_stage_with_stats(build):
    assert [s["label"] for s in build["stages"]] == ["Early", "Late"]
    assert all(s["stats"]["Life"] > 0 and s["skills"] and s["nodes"] for s in build["stages"])
    assert "Entangle" in build["gems"]


def test_item_missing_from_pob_is_shown_and_flagged(build):
    late = build["stages"][1]
    weapon = next(i for i in late["items"] if i["slot"] == "Weapon 1")
    assert weapon["name"] == "Imaginary Relic" and weapon["missing"]
    assert any("Imaginary Relic" in n for n in late["notes"])


def test_files_referenced_by_the_page_exist(site, build):
    nodes = read_js(site / "assets" / "tree.js")["nodes"]
    for s in build["stages"]:
        for n in s["nodes"]:
            assert str(n["id"]) in nodes
            assert Image.open(site / "assets" / "icons" / n["icon"]).size[0] >= 64
    page = (site / "sample" / "index.html").read_text(encoding="utf-8")
    for name in ("style.css", "build.js"):
        assert f"../assets/{name}" in page and (site / "assets" / name).is_file()
