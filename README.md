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

### Quand le jeu change

**Un patch sort.** L'ajouter à `patches` dans `leagues/<id>/league.json`, puis :

```bash
uv run poe2 update                             # teste le dernier Path of Building : builds cassés, modifiés, intacts
uv run poe2 update --commit <commit> --accept  # l'adopte, puis relancer `uv run poe2 site`
```

Sans `--accept`, rien ne change. Tant qu'un patch est plus récent que Path of Building, les pages le signalent.

**Une league se termine.**

```bash
uv run poe2 league close --end 2027-04-20      # fige les pages dans leagues/<id>/archive/
uv run poe2 league new 1.1 "Nom" --start 2027-04-30 --tree 1_1
```

Les pages figées restent sur l'accueil et ne dépendent plus de Path of Building.

### La police Fontin

Les pages utilisent [Fontin](https://www.exljbris.com/fontin.html), la police du jeu. Sa licence permet de l'utiliser sur une page,
mais pas de la redistribuer : elle n'est donc pas dans le dépôt. Télécharger la version « PC (TTF) » depuis cette page et mettre
`Fontin-Regular.ttf`, `Fontin-Bold.ttf` et `Fontin-SmallCaps.ttf` dans `vendor/fonts/`. Sans elle, les pages utilisent Alegreya Sans.

Les images des objets et des gemmes viennent de [RePoE](https://repoe-fork.github.io/poe2/), un export des données du jeu. Elles sont
téléchargées une seule fois, dans `vendor/repoe/`.

## Organisation

```
leagues/                   le contenu : un dossier par league du jeu
  1.0/
    league.json            nom, dates, patchs, version de l'arbre et de Path of Building
    builds/<build>/        guide.json (textes de la page, en anglais) + fichiers .build (leveling/, endgame/)
                           + <fichier>.character.json pour un vrai personnage : niveau, pénalité, récompenses de quête
    archive/               pages figées, une fois la league terminée
src/poe2_builder/          le code : un dossier par sujet
  cli.py                   commande `poe2`
  league.py                lecture des leagues
  paths.py                 emplacement de tous les dossiers
  pob/                     Path of Building : installation, moteur de calcul, arbre passif
  builds/                  fichiers .build, import dans PoB, comparaison entre versions, codes de partage
  site/                    génération des pages ; web/ contient styles/, scripts/ et fonts/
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
| Changer les couleurs, tailles ou espacements | `src/poe2_builder/site/web/styles/tokens.css` |
| Changer un bloc des pages | le fichier du même nom dans `web/styles/` et `web/scripts/` |
