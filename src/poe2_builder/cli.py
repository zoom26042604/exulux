"""Ligne de commande : `uv run poe2 <commande>`."""
import argparse
import time
import webbrowser
from pathlib import Path

from .paths import OUTPUT

STAT_KEYS = ["CombinedDPS", "TotalDPS", "PoisonDPS", "Life", "EnergyShield", "Mana", "Spirit",
             "Str", "Dex", "Int", "FireResist", "ColdResist", "LightningResist", "ChaosResist",
             "Armour", "Evasion", "TotalEHP", "CritChance", "Speed"]


def cmd_setup(args: argparse.Namespace) -> None:
    from .pob.install import install
    print("Path of Building @", install(args.commit))


def cmd_check(_: argparse.Namespace) -> None:
    from .pob import PobEngine
    t = time.time()
    eng = PobEngine()
    eng.g.newBuild()
    eng.recalc()
    print(f"Moteur OK ({time.time() - t:.1f}s) — {len(eng.stats())} stats calculées sur un build vide")


def cmd_stats(args: argparse.Namespace) -> None:
    from .pob import PobEngine
    from .builds.build_file import BuildFile
    from .builds.importer import load_into_engine
    from .pob.tree import TreeIndex
    files = [f for p in args.paths for f in (sorted(Path(p).rglob("*.build")) if Path(p).is_dir() else [Path(p)])]
    eng, tree = PobEngine(), TreeIndex()
    for f in files:
        b = BuildFile.load(f)
        warns = load_into_engine(eng, b, tree, level=args.level)
        print(f"\n### {f}  ->  {eng.info()}")
        for w in warns:
            print("  ! " + w)
        print("  " + " | ".join(f"{k}={round(v, 1)}" for k, v in eng.stats(STAT_KEYS).items()))


def cmd_site(args: argparse.Namespace) -> None:
    from .league import active_league
    from .site import generate
    out, league = Path(args.out), active_league()
    print(f"{league.name}, {league.game_version}")
    for b in generate(league, out):
        print(f"{b['title']}  ->  {out / b['folder'] / 'index.html'}")
    if args.open:
        webbrowser.open((out / "index.html").resolve().as_uri())


def main() -> None:
    ap = argparse.ArgumentParser(prog="poe2", description="Outils de builds Path of Exile 2")
    sub = ap.add_subparsers(required=True)
    s = sub.add_parser("setup", help="télécharge Path of Building (version fixée par la league)")
    s.add_argument("--commit", help="autre commit de PoB à utiliser")
    s.set_defaults(func=cmd_setup)
    sub.add_parser("check", help="vérifie que le moteur PoB démarre").set_defaults(func=cmd_check)
    s = sub.add_parser("stats", help="calcule les stats de fichiers .build (ou de dossiers)")
    s.add_argument("paths", nargs="+")
    s.add_argument("--level", type=int, help="niveau du personnage (défaut : estimé d'après les passifs)")
    s.set_defaults(func=cmd_stats)
    s = sub.add_parser("site", help="génère les pages de guide (builds ayant un guide.json)")
    s.add_argument("--out", default=OUTPUT / "site")
    s.add_argument("--open", action="store_true", help="ouvre le résultat dans le navigateur")
    s.set_defaults(func=cmd_site)
    args = ap.parse_args()
    args.func(args)
