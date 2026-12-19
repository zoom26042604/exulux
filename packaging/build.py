"""Fabrique le programme et son installateur Windows : `uv run python packaging/build.py`.

Résultat dans output/release/. L'installateur demande Inno Setup 6 (https://jrsoftware.org/isinfo.php) ; sans lui, on s'arrête au dossier.
La police Fontin n'est pas incluse : sa licence interdit de la redistribuer (cf. README).
"""
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from PIL import Image, ImageDraw

from poe2_builder.league import active_league
from poe2_builder.paths import POB_DIR, ROOT, VENDOR

NAME = "PoE2 Companion"
OUT = ROOT / "output" / "release"
WORK = ROOT / "output" / "package"
STAGE = WORK / "content"  # ce qui accompagne le code, rangé comme dans le dépôt


def icon(file: Path) -> None:
    """Trois passifs reliés, aux couleurs de l'arbre."""
    size = 1024
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((24, 24, size - 24, size - 24), fill="#171513", outline="#c69f62", width=44)
    points = [(512, 270), (290, 660), (734, 660)]
    for a, b in ((0, 1), (0, 2)):
        d.line((*points[a], *points[b]), fill="#c69f62", width=44)
    for (x, y), r, color in zip(points, (150, 105, 105), ("#fbe6a0", "#c69f62", "#c69f62")):
        d.ellipse((x - r, y - r, x + r, y + r), fill=color, outline="#171513", width=26)
    im.save(file, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])


def content() -> None:
    """Leagues, pages de guide, images déjà connues, et la partie de PoB qui sert aux calculs."""
    shutil.rmtree(STAGE, ignore_errors=True)
    tree = active_league().tree_version
    subprocess.run([sys.executable, "-m", "poe2_builder.cli", "site"], check=True, stdin=subprocess.DEVNULL)
    shutil.copytree(ROOT / "leagues", STAGE / "leagues")
    shutil.copytree(ROOT / "output" / "site", STAGE / "output" / "site", ignore=shutil.ignore_patterns("*.ttf"))
    if (VENDOR / "repoe").exists():
        shutil.copytree(VENDOR / "repoe", STAGE / "vendor" / "repoe")
    pob = STAGE / "vendor" / POB_DIR.name
    old_trees = [p.name for p in (POB_DIR / "src" / "TreeData").iterdir() if p.is_dir() and p.name[0].isdigit() and p.name != tree]
    shutil.copytree(POB_DIR / "src", pob / "src", ignore=lambda folder, names: {
        "src": {"Export"}, "TreeData": set(old_trees)}.get(Path(folder).name, set()) & set(names))
    shutil.copytree(POB_DIR / "runtime" / "lua", pob / "runtime" / "lua")
    shutil.copy(POB_DIR / "LICENSE.md", pob)


def program() -> Path:
    icon(WORK / "companion.ico")
    main = WORK / "main.py"
    main.write_text("from poe2_builder.companion.app import run\nrun()\n", encoding="utf-8")
    sep = os.pathsep
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir", "--name", NAME,
                    "--icon", str(WORK / "companion.ico"), "--distpath", str(OUT), "--workpath", str(WORK / "pyinstaller"), "--specpath", str(WORK),
                    "--collect-data", "poe2_builder", "--copy-metadata", "poe2-builder", "--hidden-import", "lupa.luajit21",
                    "--add-data", f"{STAGE}{sep}.", str(main)], check=True)
    return OUT / NAME


def installer(version: str) -> Path | None:
    places = [shutil.which("iscc"), *(Path(os.environ.get(v, "")) / p for v, p in (
        ("LOCALAPPDATA", "Programs/Inno Setup 6/ISCC.exe"), ("ProgramFiles(x86)", "Inno Setup 6/ISCC.exe"), ("ProgramFiles", "Inno Setup 6/ISCC.exe")))]
    iscc = next((p for p in places if p and Path(p).is_file()), None)
    if not iscc:
        return None
    subprocess.run([str(iscc), "/Q", f"/DVersion={version}", f"/DSource={OUT / NAME}", f"/DIcon={WORK / 'companion.ico'}", f"/O{OUT}",
                    str(Path(__file__).with_name("installer.iss"))], check=True)
    return OUT / f"PoE2-Companion-Setup-{version}.exe"


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    content()
    folder = program()
    setup = installer(version)
    print(f"Programme    : {folder / (NAME + '.exe')}")
    print(f"Installateur : {setup}" if setup else "Installateur : non fabriqué, Inno Setup 6 est introuvable")
