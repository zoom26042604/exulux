"""Builds sur lesquels on essaie une autre version de PoB : ceux du joueur, et ceux des tests."""
import json
import re
import shutil
from pathlib import Path

from ..league import League
from ..paths import ROOT
from . import character as char
from .campaign import Campaign
from .store import Store


def write_builds(league: League, out: Path) -> Path:
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    samples, store, campaign = ROOT / "tests" / "fixtures" / "builds", Store(), Campaign.load(league)
    if samples.exists():
        shutil.copytree(samples, out / "tests")
    for c in store.characters(league.id):
        build, name = char.to_build(store.state(c["id"]), campaign), f"{c['id']} {re.sub(r'[^\w -]+', '', c['name'])}"
        (out / f"{name}.build").write_text(json.dumps(build.raw, ensure_ascii=False), encoding="utf-8")
        (out / f"{name}.character.json").write_text(json.dumps(build.character, ensure_ascii=False), encoding="utf-8")
    return out
