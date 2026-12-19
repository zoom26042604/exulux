"""Assemble le site : output/site/index.html (accueil) + un dossier autonome par league.

Le dossier d'une league contient tout ce dont ses pages ont besoin (styles, scripts, données, images).
C'est ce qui permet de le figer en fin de league et de le recopier ensuite sans relancer PoB.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from dataclasses import replace
from pathlib import Path

from PIL import Image

from ..league import League
from ..paths import DATA, POB_SRC, VENDOR
from ..pob import PobEngine
from ..pob.tree import TreeIndex
from . import extract
from .art import GameArt
from .icons import IconStore

WEB = Path(__file__).parent / "web"
# Ordre d'assemblage. Les modules JS sont bloqués par les navigateurs sur une page ouverte depuis le disque.
SCRIPTS = ["core", "details", "header", "numbers", "equipment", "skills", "tree", "guide", "main"]
STYLES = ["tokens", "base", "header", "stages", "numbers", "equipment", "skills", "tree", "guide", "details", "home"]
SLOT_ICONS = ["amulet", "belt", "body_armour", "boots", "flask", "gloves", "helmet", "ring_left", "ring_right",
              "shield", "weapon", "weapon_swap", "shield_swap"]
HEADERS = {"rare": "RARE", "unique": "UNIQUE", "magic": "MAGIC", "white": "NORMAL"}  # cadres de titre des objets
FONTS = (VENDOR / "fonts", DATA / "fonts")  # Fontin, la police du jeu : utilisable sur une page, mais pas redistribuable (cf. README)
FRAMES = {"normal": "PSSkillFrameActive", "notable": "NotableFrameAllocated", "keystone": "KeystoneFrameAllocated",
          "socket": "JewelFrameAllocated"}


def _js(path: Path, name: str, data) -> None:
    path.write_text(f"window.{name}={json.dumps(data, ensure_ascii=False, separators=(',', ':'))};", encoding="utf-8")


def _page(title: str, body: str, assets: str, scripts: list[str] = ()) -> str:
    tags = "".join(f'<script src="{s}"></script>' for s in scripts)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark">'
            f'<link rel="stylesheet" href="{assets}/style.css"></head><body>{body}{tags}</body></html>')


def write_assets(assets: Path, eng: PobEngine, tree: TreeIndex) -> IconStore:
    assets.mkdir(parents=True, exist_ok=True)
    for kind, names, ext in (("styles", STYLES, "css"), ("scripts", SCRIPTS, "js")):
        text = "\n".join((WEB / kind / f"{n}.{ext}").read_text(encoding="utf-8") for n in names)
        if ext == "js":
            text = f"(() => {{\n{text}\n}})();\n"
        (assets / {"css": "style.css", "js": "app.js"}[ext]).write_text(text, encoding="utf-8")
    shutil.copytree(WEB / "fonts", assets / "fonts", dirs_exist_ok=True)
    for font in (f for folder in FONTS for f in folder.glob("*.ttf")):
        shutil.copy(font, assets / "fonts" / font.name.lower())
    (assets / "slots").mkdir(exist_ok=True)
    for name, rarity in HEADERS.items():
        for side in ("left", "middle", "right"):
            shutil.copy(POB_SRC / "Assets" / f"itemsheader{name}{side}.png", assets / "slots" / f"{rarity}-{side}.png")
    for name in SLOT_ICONS:
        shutil.copy(POB_SRC / "Assets" / f"icon_{name}.png", assets / "slots" / f"{name}.png")
    _js(assets / "tree.js", "TREE", extract.passive_tree(eng))
    icons = IconStore(assets / "icons", extract.icon_sources(tree))
    (assets / "frames").mkdir(exist_ok=True)
    for name, source in FRAMES.items():
        if (frame := icons.image(source)) is not None:  # sans image, l'arbre dessine un simple cercle
            frame.save(assets / "frames" / f"{name}.webp", quality=90)
    return icons


def write_art(ascendancy: str, character: str, assets: Path, icons: IconStore) -> str | None:
    """Illustration de l'ascendance (à défaut, de la classe)."""
    for name in (ascendancy, character):
        if (art := icons.image(f"Classes{name}")) is not None:
            file = re.sub(r"\W+", "-", name.lower()) + ".webp"
            (assets / "art").mkdir(exist_ok=True)
            art.resize((1100, 1100), Image.LANCZOS).save(assets / "art" / file, quality=86)
            return file
    return None


def add_pictures(data: dict, icons: IconStore, pictures: GameArt) -> None:
    """Ajoute leurs images aux passifs et aux objets d'une étape."""
    for n in data["nodes"]:
        n["icon"] = icons.get(n.get("icon"))
    for i in data["items"]:
        unique = i["rarity"] == "UNIQUE"
        i["art"] = pictures.get("unique", i["name"].split(", ")[0]) if unique else pictures.get("base", i["base"])


def gem_cards(eng: PobEngine, names: set[str], icons: IconStore, pictures: GameArt) -> dict[str, dict]:
    gems = {}
    for name in sorted(names):
        if info := extract.gem(eng, name):
            art = pictures.get("support", name) if info["support"] else None
            gems[name] = info | {"icon": icons.get(info.get("icon")), "art": art}
    return gems


def _build_page(eng: PobEngine, tree: TreeIndex, league: League, folder: Path, out: Path, icons: IconStore) -> dict:
    pictures = GameArt(out / "assets" / "items")
    guide = json.loads((folder / "guide.json").read_text(encoding="utf-8"))
    page = out / folder.name
    (page / "files").mkdir(parents=True, exist_ok=True)
    stages = []
    for s in guide["stages"]:
        data = extract.stage(eng, tree, folder / s["file"])
        data["notes"] += s.get("notes", [])  # limites propres à ce build, écrites dans guide.json
        add_pictures(data, icons, pictures)
        name = Path(s["file"]).name
        shutil.copy(folder / s["file"], page / "files" / name)
        stages.append(s | data | {"file": name, "group": "Endgame" if "endgame" in Path(s["file"]).parts else "Campaign"})
    names = {g["name"] for s in stages for skill in s["skills"] for g in skill}
    names |= set(re.findall(r"\[\[(.+?)\]\]", json.dumps(guide, ensure_ascii=False)))
    gems = gem_cards(eng, names, icons, pictures)
    last = stages[-1]
    art = write_art(last["ascendancy"], last["class"], out / "assets", icons)
    _js(page / "data.js", "BUILD", guide | {"stages": stages, "gems": gems, "art": art, "league": {
        "name": league.name, "gameVersion": league.game_version, "pobDate": league.pob_date,
        "late": league.pob_may_be_late, "end": league.end}})
    (page / "index.html").write_text(
        _page(guide["title"], '<div id="app"></div>', "../assets",
              ["../assets/tree.js", "data.js", "../assets/app.js"]), encoding="utf-8")
    return {"folder": folder.name, "title": guide["title"], "summary": guide["summary"], "kind": guide.get("kind", ""),
            "class": last["class"], "ascendancy": last["ascendancy"], "stages": [s["label"] for s in stages],
            "art": art}


def _league_site(league: League, out: Path) -> None:
    """Dossier autonome d'une league, calculé avec PoB."""
    eng, tree = PobEngine(), TreeIndex(league.tree_version)
    eng.g.newBuild()
    icons = write_assets(out / "assets", eng, tree)
    done = [_build_page(eng, tree, league, g.parent, out, icons) for g in sorted(league.builds.glob("*/guide.json"))]
    (out / "builds.json").write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")


def _library(league: League, out: Path) -> str:
    """Builds d'une league sur la page d'accueil, lus dans son dossier généré."""
    e = html.escape
    items = ""
    for b in json.loads((out / league.id / "builds.json").read_text(encoding="utf-8")):
        art = f'<img src="{league.id}/assets/art/{e(b["art"])}" alt="" width="1100" height="1100">' if b["art"] else ""
        kind = f'<p class="kind">{e(b["kind"].capitalize())}</p>' if b["kind"] else ""
        items += (f'<li><a class="build" href="{league.id}/{e(b["folder"])}/index.html">{art}<div>'
                  f'<h3>{e(b["title"])}</h3><p class="who">{e(b["ascendancy"])} {e(b["class"])}</p><p>{e(b["summary"])}</p>'
                  f'<p class="range">{e(" to ".join(dict.fromkeys((b["stages"][0], b["stages"][-1]))))}</p>{kind}</div></a></li>')
    when = f"Ended {league.end}" if league.end else f"Version {league.game_version}"
    content = f'<ul class="builds">{items}</ul>' if items else '<p class="empty">No builds yet for this league.</p>'
    return f'<section class="league"><header><h2>{e(league.name)}</h2><p>{e(when)}</p></header>{content}</section>'


def generate(league: League, past: list[League], out: Path) -> None:
    """Génère tout le site : la league en cours avec PoB, les leagues terminées depuis leur archive."""
    if (out / "index.html").exists() and (out / league.id).exists():
        shutil.rmtree(out / league.id)  # pas de restes d'un build renommé ou supprimé
    _league_site(league, out / league.id)
    shown = [league]
    for old in sorted(past, key=lambda x: x.start, reverse=True):
        if old.archive.is_dir():
            shutil.copytree(old.archive, out / old.id, dirs_exist_ok=True)
            shown.append(old)
    body = f'<main class="home"><h1>Path of Exile 2 builds</h1>{"".join(_library(x, out) for x in shown)}</main>'
    (out / "index.html").write_text(_page("Path of Exile 2 builds", body, f"{league.id}/assets"), encoding="utf-8")


def archive(league: League, end: str) -> None:
    """Fige les pages de la league dans son dossier archive/."""
    if league.archive.exists():
        raise RuntimeError(f"{league.archive} existe déjà.")
    part = league.archive.with_name("archive.part")  # l'archive n'apparaît que complète
    shutil.rmtree(part, ignore_errors=True)
    _league_site(replace(league, end=end), part)
    part.rename(league.archive)
