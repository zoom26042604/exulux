import json
import re
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from poe2_builder.league import League, active_league
from poe2_builder.paths import ROOT
from poe2_builder.site import archive, generate
from poe2_builder.site.generate import FRAMES

generate_module = sys.modules["poe2_builder.site.generate"]  # le paquet exporte une fonction du même nom


def read_js(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip(";"))


@pytest.fixture(scope="module")
def league(tmp_path_factory) -> League:
    folder = tmp_path_factory.mktemp("league")
    return replace(active_league(), id="9.0", tree_version="1_0", builds=ROOT / "tests/fixtures/builds", archive=folder / "archive")


@pytest.fixture(scope="module")
def site(league, tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    generate(league, [], out)
    return out


@pytest.fixture(scope="module")
def build(site):
    return read_js(site / "9.0" / "sample" / "data.js")


def test_page_has_every_stage_with_stats(build):
    assert [s["label"] for s in build["stages"]] == ["Early", "Late"]
    assert all(s["stats"]["Life"] > 0 and s["skills"] and s["nodes"] for s in build["stages"])
    assert "Entangle" in build["gems"]


def test_item_missing_from_pob_is_shown_and_flagged(build):
    late = build["stages"][1]
    weapon = next(i for i in late["items"] if i["slot"] == "Weapon 1")
    assert weapon["name"] == "Imaginary Relic" and weapon["missing"]
    assert any("Imaginary Relic" in n for n in late["notes"])


def test_page_says_which_versions_its_numbers_come_from(league, build):
    assert build["league"]["gameVersion"] == league.game_version
    assert build["league"]["pobDate"] == league.pob_date


def test_files_referenced_by_the_page_exist(site, build):
    root, page = site / "9.0", site / "9.0" / "sample"
    nodes = read_js(root / "assets" / "tree.js")["nodes"]
    for s in build["stages"]:
        assert (page / "files" / s["file"]).is_file()
        for n in s["nodes"]:
            assert str(n["id"]) in nodes
            assert Image.open(root / "assets" / "icons" / n["icon"]).size[0] >= 64
    assert (root / "assets" / "art" / build["art"]).is_file()
    html = (page / "index.html").read_text(encoding="utf-8")
    for ref in re.findall(r'(?:src|href)="([^"]+)"', html):
        assert (page / ref).is_file(), ref
    css = (root / "assets" / "style.css").read_text(encoding="utf-8")
    for ref in re.findall(r"url\(([^)]+)\)", css):
        assert (root / "assets" / ref).is_file(), ref
    assert all((root / "assets" / "frames" / f"{f}.webp").is_file() for f in FRAMES)


def test_home_links_to_every_build(site):
    home = (site / "index.html").read_text(encoding="utf-8")
    assert 'href="9.0/sample/index.html"' in home and "Sample build" in home


def test_past_league_is_shown_from_its_archive_without_pob(league, site, tmp_path, monkeypatch):
    archive(league, "2027-04-20")
    assert read_js(league.archive / "sample" / "data.js")["league"]["end"] == "2027-04-20"
    with pytest.raises(RuntimeError, match="existe déjà"):
        archive(league, "2027-04-20")

    def fake_site(current, out):  # la nouvelle league n'a encore aucun build ; PoB ne doit pas servir
        (out / "assets").mkdir(parents=True)
        (out / "builds.json").write_text("[]", encoding="utf-8")

    monkeypatch.setattr(generate_module, "_league_site", fake_site)
    old = replace(league, name="Old league", end="2027-04-20")
    generate(replace(league, id="9.1", name="New league"), [old], tmp_path)
    home = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert home.index("New league") < home.index("Old league") and "No builds yet" in home
    assert (tmp_path / "9.0" / "sample" / "index.html").is_file()
