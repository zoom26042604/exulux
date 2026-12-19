# PoE2 Builder

Analyse et génération de builds **Path of Exile 2** (campagne → endgame) en s'appuyant sur le vrai moteur
de calcul de [Path of Building PoE2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2),
exécuté en headless depuis Python.

## Installation

Prérequis : [uv](https://docs.astral.sh/uv/) et git.

```bash
uv sync
uv run poe2 setup    # télécharge Path of Building (version épinglée) dans vendor/
uv run poe2 check    # vérifie que le moteur démarre
```

## Utilisation

```bash
uv run poe2 stats data/builds/raxx-plant-oracle-druid/endgame/2-endgame.build
uv run poe2 stats data/builds --level 90     # tous les builds d'un dossier
uv run pytest                                # tests
```

Les fichiers `.build` sont le format du *Build Planner* du jeu (Mobalytics, maxroll, PoB savent les exporter).
Les placer dans `Documents\My Games\Path of Exile 2\BuildPlanner\` pour les voir en jeu.

## Organisation

```
src/poe2_builder/
  cli.py                 commande `poe2`
  engine/                pont Python ↔ Path of Building (Lua via lupa/LuaJIT)
    pob.py               PobEngine : chargement, recalcul, lecture des stats
    vendor.py            version épinglée de PoB + installation
    lua/                 remplacements Lua des modules natifs
  formats/
    buildplanner.py      import des fichiers .build vers PoB
    pob_code.py          codes de partage PoB (base64 + zlib)
data/builds/<build>/     builds de référence (leveling par acte, endgame par palier)
docs/research.md         notes : mécaniques, sources de données, limites connues
tests/
vendor/                  Path of Building (non versionné)
```
