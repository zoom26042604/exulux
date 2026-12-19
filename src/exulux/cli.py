"""Ligne de commande : `uv run exulux <commande>`."""
import argparse
import datetime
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
    from .builds.build_file import BuildFile
    from .builds.importer import load_into_engine
    from .pob import PobEngine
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


def cmd_app(_: argparse.Namespace) -> None:
    from .app.window import run
    run()


def cmd_play(args: argparse.Namespace) -> None:
    from .app.server import make_server
    from .app.service import App
    print("Démarrage de Path of Building...")
    app = App(OUTPUT / "app")
    try:
        server = make_server(app, args.port)
    except OSError:
        raise RuntimeError(f"le port {args.port} est déjà pris. Exulux est peut-être déjà ouvert ; sinon : --port {args.port + 1}") from None
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Exulux : {url}  (Ctrl+C pour l'arrêter)")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def cmd_update(args: argparse.Namespace) -> None:
    from .app.check import write_builds
    from .builds.check import compare, snapshot_with
    from .league import active_league, edit
    from .paths import OUTPUT, POB_DIR
    from .pob.install import CANDIDATE, install, install_candidate, remove_candidate
    league = active_league()
    try:
        commit, date = install_candidate(args.commit)
        if commit == league.pob_commit:
            print(f"Path of Building n'a pas bougé depuis le {league.pob_date} ({commit[:7]}).")
            return
        print(f"PoB {league.pob_commit[:7]} ({league.pob_date}) -> {commit[:7]} ({date})")
        OUTPUT.mkdir(exist_ok=True)
        builds = write_builds(league, OUTPUT / "check")
        before, after = (snapshot_with(d, builds, league.tree_version, OUTPUT / "check.json") for d in (POB_DIR, CANDIDATE))
        diffs = compare(before, after)
    finally:
        remove_candidate()
    for d in diffs:
        print(f"\n[{d.status}] {d.stage}")
        for p in d.problems:
            print(f"  - {p}")
        for p in d.fixed:
            print(f"  + réglé : {p}")
        for k, (a, b) in d.stats.items():
            print(f"  {k} : {a:,.0f} -> {b:,.0f}" + (f" ({(b - a) / abs(a):+.0%})" if a else ""))
    count = {s: sum(d.status == s for d in diffs) for s in ("cassé", "modifié", "intact")}
    print("\n" + ", ".join(f"{n} {s}{'s' if n > 1 else ''}" for s, n in count.items()))
    if args.accept:
        install(commit)
        edit(league.folder, pobCommit=commit, pobDate=date)
        print("Version adoptée.")
    else:
        print(f"Rien n'a été changé. Pour adopter : uv run exulux update --commit {commit} --accept")


def cmd_league_close(args: argparse.Namespace) -> None:
    from .league import active_league, edit
    league = active_league()
    edit(league.folder, end=args.end)
    print(f"{league.name} est terminée. Crée la suivante avec `uv run exulux league new`.")


def cmd_league_new(args: argparse.Namespace) -> None:
    from .league import create
    print("Créée :", create(args.id, args.name, args.start, args.tree))


def _date(text: str) -> str:
    return datetime.date.fromisoformat(text).isoformat()


def main() -> None:
    ap = argparse.ArgumentParser(prog="exulux", description="Compagnon de builds pour Path of Exile 2")
    sub = ap.add_subparsers(required=True)
    s = sub.add_parser("setup", help="télécharge Path of Building (version fixée par la league)")
    s.add_argument("--commit", help="autre commit de PoB à utiliser")
    s.set_defaults(func=cmd_setup)
    sub.add_parser("check", help="vérifie que le moteur PoB démarre").set_defaults(func=cmd_check)
    s = sub.add_parser("stats", help="calcule les stats de fichiers .build (ou de dossiers)")
    s.add_argument("paths", nargs="+")
    s.add_argument("--level", type=int, help="niveau du personnage (défaut : estimé d'après les passifs)")
    s.set_defaults(func=cmd_stats)
    s = sub.add_parser("app", help="ouvre l'application dans sa propre fenêtre")
    s.set_defaults(func=cmd_app)
    s = sub.add_parser("play", help="ouvre l'application dans le navigateur (pour la développer)")
    s.add_argument("--port", type=int, default=8750)
    s.add_argument("--no-open", action="store_true", help="n'ouvre pas le navigateur")
    s.set_defaults(func=cmd_play)
    s = sub.add_parser("update", help="teste une autre version de PoB sur les builds, sans rien changer")
    s.add_argument("--commit", help="commit de PoB, identifiant complet (défaut : le plus récent)")
    s.add_argument("--accept", action="store_true", help="adopte cette version après le rapport")
    s.set_defaults(func=cmd_update)
    s = sub.add_parser("league", help="termine une league ou en commence une")
    actions = s.add_subparsers(required=True)
    s = actions.add_parser("close", help="termine la league en cours")
    s.add_argument("--end", type=_date, default=datetime.date.today().isoformat(), help="date de fin, AAAA-MM-JJ")
    s.set_defaults(func=cmd_league_close)
    s = actions.add_parser("new", help="crée le dossier de la league suivante")
    s.add_argument("id", help="ex. 1.1")
    s.add_argument("name", help="ex. \"Conquerors of Wraeclast\"")
    s.add_argument("--start", type=_date, required=True, help="date de début, AAAA-MM-JJ")
    s.add_argument("--tree", required=True, help="version de l'arbre dans PoB, ex. 1_1")
    s.set_defaults(func=cmd_league_new)
    args = ap.parse_args()
    try:
        args.func(args)
    except RuntimeError as e:  # erreurs prévues : le message suffit
        raise SystemExit(f"Erreur : {e}") from None
