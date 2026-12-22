"""Builds the program and its Windows installer: `uv run python packaging/build.py`.

Output goes to output/release/. The installer needs Inno Setup 6 (https://jrsoftware.org/isinfo.php); without it, only the folder is built.
The pictures of PoB weigh 129 MB: only those the page shows are included, already made (23 MB).
Neither the Fontin font (licence) nor the item pictures (downloaded when needed) are included.
"""
import os
import shutil
import subprocess
import sys
import tomllib
from importlib.metadata import distribution
from pathlib import Path

from pack import write_pack
from packaging.requirements import Requirement
from PIL import Image, ImageDraw

from exulux.league import active_league
from exulux.paths import POB_DIR, ROOT
from exulux.pob import PobEngine
from exulux.pob.tree import TreeIndex
from exulux.sheet.assets import write_every_picture

NAME = "Exulux"
OUT = ROOT / "output" / "release"
WORK = ROOT / "output" / "package"
PICTURES = (".zst", ".png", ".jpg", ".dds", ".webp")
UNUSED = ("PIL._avif", "PIL._imagingft", "PIL._imagingcms", "PIL._imagingtk", "tkinter", "setuptools", "pkg_resources")  # 11 MB
STAGE = WORK / "content"  # what goes along with the code, laid out as in the repository


def icon(file: Path) -> None:
    """Three linked passives, in the colours of the tree."""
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
    """Leagues, and the part of PoB used for calculations."""
    shutil.rmtree(STAGE, ignore_errors=True)
    tree = active_league().tree_version
    shutil.copytree(ROOT / "leagues", STAGE / "leagues")
    pob = STAGE / "vendor" / POB_DIR.name
    old_trees = [p.name for p in (POB_DIR / "src" / "TreeData").iterdir() if p.is_dir() and p.name[0].isdigit() and p.name != tree]
    shutil.copytree(POB_DIR / "src", pob / "src", ignore=lambda folder, names: {
        "src": {"Export"}, "TreeData": set(old_trees)}.get(Path(folder).name, set()) & set(names) | {n for n in names if n.lower().endswith(PICTURES)})
    shutil.copytree(POB_DIR / "runtime" / "lua", pob / "runtime" / "lua")
    shutil.copy(POB_DIR / "LICENSE.md", pob)


def pictures() -> None:
    engine = PobEngine()
    engine.run("newBuild()")
    write_every_picture(STAGE / "pictures", engine, TreeIndex(active_league().tree_version))


def licenses() -> None:
    """Licence texts of everything the program includes. PoB's stays next to its code."""
    out = STAGE / "licenses"
    out.mkdir()
    shutil.copy(ROOT / "LICENSE", out / "Exulux.txt")
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", out / "Python.txt")
    shutil.copytree(Path(__file__).with_name("licenses"), out, dirs_exist_ok=True)  # libraries without a licence text in their package
    todo, seen = [NAME.lower(), "pyinstaller", "setuptools", "packaging"], set()  # packaging: its Apache licence is also OpenSSL's
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        dist = distribution(name)
        texts = [f for f in dist.files or [] if f.parts[0].endswith(".dist-info") and f.name.upper().startswith(("LICEN", "COPYING", "NOTICE", "AUTHORS"))]
        for f in texts:
            shutil.copy(dist.locate_file(f), out / f"{dist.name}-{f.name}")
        if not texts and dist.name.lower() != NAME.lower():
            (out / f"{dist.name}.txt").write_text(f"{dist.name} {dist.version}\n{dist.metadata.as_string()}", encoding="utf-8")
        for r in map(Requirement, dist.requires or []):
            if not r.marker or r.marker.evaluate({"extra": ""}):
                todo.append(r.name)


def program() -> Path:
    icon(WORK / "exulux.ico")
    main = WORK / "main.py"
    main.write_text("from exulux.app.window import run\nrun()\n", encoding="utf-8")
    sep = os.pathsep
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir", "--name", NAME,
                    "--icon", str(WORK / "exulux.ico"), "--distpath", str(OUT), "--workpath", str(WORK / "pyinstaller"), "--specpath", str(WORK),
                    "--collect-data", "exulux", "--copy-metadata", "exulux", "--hidden-import", "lupa.luajit21",
                    *(x for m in UNUSED for x in ("--exclude-module", m)),
                    "--add-data", f"{STAGE}{sep}.", str(main)],
                   # Same code, same files: an update only downloads what differs. PyInstaller needs a fixed hash seed and date for that
                   check=True, env=os.environ | {"PYTHONHASHSEED": "1", "SOURCE_DATE_EPOCH": "1767225600"})
    return OUT / NAME


def installer(version: str) -> Path | None:
    places = [shutil.which("iscc"), *(Path(os.environ.get(v, "")) / p for v, p in (
        ("LOCALAPPDATA", "Programs/Inno Setup 6/ISCC.exe"), ("ProgramFiles(x86)", "Inno Setup 6/ISCC.exe"), ("ProgramFiles", "Inno Setup 6/ISCC.exe")))]
    iscc = next((p for p in places if p and Path(p).is_file()), None)
    if not iscc:
        return None
    subprocess.run([str(iscc), "/Q", f"/DVersion={version}", f"/DSource={OUT / NAME}", f"/DIcon={WORK / 'exulux.ico'}", f"/O{OUT}",
                    str(Path(__file__).with_name("installer.iss"))], check=True)
    return OUT / f"Exulux-Setup-{version}.exe"


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    content()
    pictures()
    licenses()
    folder = program()
    setup = installer(version)
    pack, _ = write_pack(folder, version, OUT)
    print(f"Program:{folder / (NAME + '.exe')}")
    print(f"Small updates: {pack}")
    print(f"Installer: {setup}" if setup else "Installer: not built, Inno Setup 6 was not found")
