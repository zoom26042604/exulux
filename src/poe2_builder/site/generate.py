"""Assemble les pages : leagues/<id>/builds/<build>/ (guide.json + fichiers .build) -> output/site/."""
from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

from ..league import League
from ..paths import POB_SRC
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from . import extract
from .icons import IconStore

WEB = Path(__file__).parent / "web"
SLOT_ICONS = ["amulet", "belt", "body_armour", "boots", "flask", "gloves", "helmet", "ring_left", "ring_right",
              "shield", "weapon", "weapon_swap", "shield_swap"]


def _js(path: Path, name: str, data) -> None:
    path.write_text(f"window.{name}={json.dumps(data, ensure_ascii=False, separators=(',', ':'))};", encoding="utf-8")


def _page(title: str, body: str, scripts: list[str], root: str = "") -> str:
    tags = "".join(f'<script src="{s}"></script>' for s in scripts)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<link rel="stylesheet" href="{root}assets/style.css"></head><body>{body}{tags}</body></html>')


def _build_page(eng: PobEngine, tree: TreeIndex, folder: Path, out: Path, icons: IconStore) -> dict:
    guide = json.loads((folder / "guide.json").read_text(encoding="utf-8"))
    stages = []
    for s in guide["stages"]:
        data = extract.stage(eng, tree, folder / s["file"])
        for n in data["nodes"]:
            n["icon"] = icons.get(n.get("icon"))
        stages.append(s | data)
    names = {g["name"] for s in stages for skill in s["skills"] for g in skill}
    names |= set(re.findall(r"\[\[(.+?)\]\]", json.dumps(guide, ensure_ascii=False)))
    gems = {}
    for name in sorted(names):
        if info := extract.gem(eng, name):
            gems[name] = info | {"icon": icons.get(info.get("icon"))}
    page = out / folder.name
    page.mkdir(exist_ok=True)
    _js(page / "data.js", "BUILD", guide | {"stages": stages, "gems": gems})
    (page / "index.html").write_text(
        _page(guide["title"], '<div id="app"></div>', ["../assets/tree.js", "data.js", "../assets/build.js"], "../"),
        encoding="utf-8")
    last = stages[-1]
    return {"folder": folder.name, "title": guide["title"], "summary": guide["summary"], "kind": guide.get("kind", ""),
            "class": last["class"], "ascendancy": last["ascendancy"], "stages": [s["label"] for s in stages]}


def generate(league: League, out: Path) -> list[dict]:
    """Génère le site d'une league à partir de ses builds ayant un guide.json."""
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for f in WEB.iterdir():
        shutil.copy(f, assets / f.name)
    for name in SLOT_ICONS:
        shutil.copy(POB_SRC / "Assets" / f"icon_{name}.png", assets / f"{name}.png")
    eng, tree = PobEngine(), TreeIndex(league.tree_version)
    eng.g.newBuild()
    _js(assets / "tree.js", "TREE", extract.passive_tree(eng))
    icons = IconStore(assets / "icons", extract.icon_sources(tree))
    done = [_build_page(eng, tree, g.parent, out, icons) for g in sorted(league.builds.glob("*/guide.json"))]

    e = html.escape
    rows = "".join(
        f'<li><a href="{e(b["folder"])}/index.html"><h2>{e(b["title"])}</h2><p class="who">{e(b["ascendancy"])} {e(b["class"])}'
        f'{", " + e(b["kind"]) if b["kind"] else ""}</p><p>{e(b["summary"])}</p>'
        f'<p class="steps">{"".join(f"<span>{e(s)}</span>" for s in b["stages"])}</p></a></li>' for b in done)
    (out / "index.html").write_text(
        _page("PoE2 builds", f'<main class="library"><h1>Builds</h1><ul>{rows}</ul></main>', []), encoding="utf-8")
    return done
