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
uv run poe2 stats leagues/1.0/builds/raxx-plant-oracle-druid/endgame/2-endgame.build
uv run poe2 stats leagues/1.0/builds                # tous les builds d'un dossier, niveau estimé d'après les passifs
uv run poe2 stats leagues/1.0/builds --level 90     # niveau imposé
uv run poe2 site --open                      # pages de guide dans output/site/, ouvertes dans le navigateur
uv run pytest                                # tests
```

Les fichiers `.build` sont le format du *Build Planner* du jeu (Mobalytics, maxroll, PoB savent les exporter).
Les placer dans `Documents\My Games\Path of Exile 2\BuildPlanner\` pour les voir en jeu.

## Organisation

```
leagues/                   le contenu : un dossier par league du jeu
  1.0/
    league.json            nom, dates, patchs, version de l'arbre et de Path of Building
    builds/<build>/        guide.json (textes de la page, en anglais) + fichiers .build (leveling/, endgame/)
src/poe2_builder/          le code : un dossier par sujet
  cli.py                   commande `poe2`
  league.py                lecture des leagues
  paths.py                 emplacement de tous les dossiers
  pob/                     Path of Building : installation, moteur de calcul, arbre passif
  builds/                  fichiers .build, import dans PoB, codes de partage
  site/                    génération des pages ; web/ contient le CSS et le JavaScript
tests/                     même découpage que src/, avec un build d'exemple dans fixtures/
docs/                      research.md (connaissances du jeu), design/ (décisions)
vendor/                    Path of Building (téléchargé, non versionné)
output/                    pages générées (non versionné)
```

### Où aller pour…

| Besoin | Endroit |
|---|---|
| Modifier un build ou le texte de sa page | `leagues/<id>/builds/<build>/` |
| Noter un patch du jeu | `leagues/<id>/league.json` |
| Changer l'apparence des pages | `src/poe2_builder/site/web/` |
| Démarrer une nouvelle league | donner une date de fin (`end`) à l'ancienne, créer `leagues/<id>/` avec son `league.json` |
