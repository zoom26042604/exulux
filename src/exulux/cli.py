"""Command line: `uv run exulux <command>`."""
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
    print(f"Engine OK ({time.time() - t:.1f}s), {len(eng.stats())} stats calculated on an empty build")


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
    print("Starting Path of Building...")
    app = App(OUTPUT / "app")
    try:
        server = make_server(app, args.port)
    except OSError:
        raise RuntimeError(f"port {args.port} is already in use. Exulux may already be open; if not: --port {args.port + 1}") from None
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Exulux: {url}  (Ctrl+C to stop it)")
    if not args.no_open:
        webbrowser.open(url)
    app.ahead.start()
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
            print(f"Path of Building has not changed since {league.pob_date} ({commit[:7]}).")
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
            print(f"  + fixed: {p}")
        for k, (a, b) in d.stats.items():
            print(f"  {k}: {a:,.0f} -> {b:,.0f}" + (f" ({(b - a) / abs(a):+.0%})" if a else ""))
    count = {s: sum(d.status == s for d in diffs) for s in ("broken", "changed", "intact")}
    print("\n" + ", ".join(f"{n} {s}" for s, n in count.items()))
    if args.accept:
        install(commit)
        edit(league.folder, pobCommit=commit, pobDate=date)
        print("Version adopted.")
    else:
        print(f"Nothing was changed. To adopt it: uv run exulux update --commit {commit} --accept")


def cmd_league_close(args: argparse.Namespace) -> None:
    from .league import active_league, edit
    league = active_league()
    edit(league.folder, end=args.end)
    print(f"{league.name} is closed. Create the next one with `uv run exulux league new`.")


def cmd_league_new(args: argparse.Namespace) -> None:
    from .league import create
    print("Created:", create(args.id, args.name, args.start, args.tree))


def _date(text: str) -> str:
    return datetime.date.fromisoformat(text).isoformat()


def main() -> None:
    ap = argparse.ArgumentParser(prog="exulux", description="Build companion for Path of Exile 2")
    sub = ap.add_subparsers(required=True)
    s = sub.add_parser("setup", help="download Path of Building (version set by the league)")
    s.add_argument("--commit", help="other PoB commit to use")
    s.set_defaults(func=cmd_setup)
    sub.add_parser("check", help="check that the PoB engine starts").set_defaults(func=cmd_check)
    s = sub.add_parser("stats", help="calculate the stats of .build files (or folders)")
    s.add_argument("paths", nargs="+")
    s.add_argument("--level", type=int, help="character level (default: estimated from the passives)")
    s.set_defaults(func=cmd_stats)
    s = sub.add_parser("app", help="open the application in its own window")
    s.set_defaults(func=cmd_app)
    s = sub.add_parser("play", help="open the application in the browser (to develop it)")
    s.add_argument("--port", type=int, default=8750)
    s.add_argument("--no-open", action="store_true", help="do not open the browser")
    s.set_defaults(func=cmd_play)
    s = sub.add_parser("update", help="try another version of PoB on the builds, without changing anything")
    s.add_argument("--commit", help="PoB commit, full id (default: the latest)")
    s.add_argument("--accept", action="store_true", help="adopt this version after the report")
    s.set_defaults(func=cmd_update)
    s = sub.add_parser("league", help="close a league or start one")
    actions = s.add_subparsers(required=True)
    s = actions.add_parser("close", help="close the current league")
    s.add_argument("--end", type=_date, default=datetime.date.today().isoformat(), help="end date, YYYY-MM-DD")
    s.set_defaults(func=cmd_league_close)
    s = actions.add_parser("new", help="create the folder of the next league")
    s.add_argument("id", help="e.g. 1.1")
    s.add_argument("name", help="e.g. \"Conquerors of Wraeclast\"")
    s.add_argument("--start", type=_date, required=True, help="start date, YYYY-MM-DD")
    s.add_argument("--tree", required=True, help="tree version in PoB, e.g. 1_1")
    s.set_defaults(func=cmd_league_new)
    args = ap.parse_args()
    try:
        args.func(args)
    except RuntimeError as e:  # expected errors: the message is enough
        raise SystemExit(f"Error: {e}") from None
