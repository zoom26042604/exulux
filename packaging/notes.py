"""Numéro de version (--version), ou notes de cette version lues dans CHANGELOG.md. Échoue si elles manquent."""
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
if "--version" in sys.argv:
    print(version)
else:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    found = re.search(rf"^## {re.escape(version)} .*?\n(.+?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
    if not found:
        sys.exit(f"CHANGELOG.md ne parle pas de la version {version}")
    print(found[1].strip())
