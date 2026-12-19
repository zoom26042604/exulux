# PoE2 Builder

Analyse et génération de builds **Path of Exile 2** (campagne → endgame) en s'appuyant sur le vrai moteur
de calcul de [Path of Building PoE2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2),
exécuté en headless depuis Python.

## Installer le programme

Lancer `PoE2-Companion-Setup-<version>.exe` : il s'installe sans droits d'administrateur et ajoute un raccourci. Path of Building et les
guides de la league sont dedans. Windows peut afficher « éditeur inconnu », car le programme n'est pas signé :
« Informations complémentaires », puis « Exécuter quand même ».

Les personnages et les builds sont dans `%LOCALAPPDATA%\PoE2 Companion`. Une mise à jour ou une désinstallation n'y touche pas. Pour
changer d'ordinateur : Settings, « Save a copy », puis « Add these builds » sur l'autre.

## Travailler sur le projet

Prérequis : [uv](https://docs.astral.sh/uv/) et git.

```bash
uv sync
uv run poe2 setup    # télécharge Path of Building (version épinglée) dans vendor/
uv run poe2 check    # vérifie que le moteur démarre
```

## Le compagnon

```bash
uv run poe2 app      # dans sa fenêtre
uv run poe2 play     # dans le navigateur, pour développer
```

Il suit un personnage du niveau 1 à l'endgame :

| Page | Ce qu'elle dit |
|---|---|
| Now | prochains passifs, gemmes à changer, équipement à remplacer, récompenses de la zone |
| Gear | si un objet copié dans le jeu (Ctrl+C) vaut mieux que l'actuel, et quoi chercher par emplacement |
| Character | fiche complète, gemmes et arbre modifiables, historique avec retour en arrière, fichier pour le jeu |
| Campaign | récompenses permanentes obtenues et restantes |
| Builds | tous les personnages, les builds préparés, les guides, et de quoi en créer |
| Settings | niveau, priorité, import d'un code Path of Building, copie de tous les builds |

Les gains sont calculés par Path of Building. Un passif qui dépend d'une situation (ennemi cloué, choqué...) ne compte que si
elle est cochée dans Settings. « Follow my game » lit le journal du jeu pour proposer les changements de niveau et de passifs ;
il est désactivé par défaut, ignore le chat et ne touche jamais au jeu. Tout reste sur l'ordinateur.

Un unique garde toujours les mêmes modificateurs, seules ses valeurs varient. Leurs plages viennent de Path of Building ou, pour un unique
trop récent, de la copie avancée du jeu (Ctrl+Alt+C).

## Autres commandes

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

Penser à écrire le `campaign.json` de la nouvelle league : sans lui, le compagnon marche mais ne compte pas les récompenses.

Les pages figées restent sur l'accueil et ne dépendent plus de Path of Building.

### Publier une version

Monter `version` dans `pyproject.toml`, puis, avec [Inno Setup 6](https://jrsoftware.org/isinfo.php) installé :

```bash
uv run python packaging/build.py               # output/release/PoE2-Companion-Setup-<version>.exe
```

À refaire après une mise à jour de Path of Building, un nouveau guide ou une nouvelle league.

### La police Fontin

Les pages utilisent [Fontin](https://www.exljbris.com/fontin.html), la police du jeu. Sa licence permet de l'utiliser sur une page,
mais pas de la redistribuer : elle n'est donc pas dans le dépôt. Télécharger la version « PC (TTF) » depuis cette page et mettre
`Fontin-Regular.ttf`, `Fontin-Bold.ttf` et `Fontin-SmallCaps.ttf` dans `vendor/fonts/`
(projet) ou `%LOCALAPPDATA%\PoE2 Companion\fonts\` (programme installé). Sans elle, les pages utilisent Alegreya Sans.

Les images des objets et des gemmes viennent de [RePoE](https://repoe-fork.github.io/poe2/), un export des données du jeu. Elles sont
téléchargées une seule fois, dans `vendor/repoe/`.

## Organisation

```
leagues/                   le contenu : un dossier par league du jeu
  1.0/
    league.json            nom, dates, patchs, version de l'arbre et de Path of Building
    campaign.json          récompenses permanentes de la campagne
    builds/<build>/        guide.json (textes de la page, en anglais) + fichiers .build (leveling/, endgame/)
                           + <fichier>.character.json pour un vrai personnage : niveau, pénalité, récompenses de quête
    archive/               pages figées, une fois la league terminée
src/poe2_builder/          le code : un dossier par sujet
  cli.py                   commande `poe2`
  league.py                lecture des leagues
  paths.py                 emplacement de tous les dossiers
  pob/                     Path of Building : installation, moteur de calcul, arbre passif
  builds/                  fichiers .build, import dans PoB, comparaison entre versions, codes de partage
  companion/               compagnon de jeu : conseils, suivi, serveur local ; web/ contient son interface
  site/                    génération des pages ; web/ contient styles/, scripts/ et fonts/
packaging/                 fabrication du programme et de son installateur
tests/                     même découpage que src/, avec un build d'exemple dans fixtures/
docs/                      research.md (connaissances du jeu), design/ (décisions)
vendor/                    Path of Building (téléchargé, non versionné)
output/                    pages générées (non versionné)
```

### Où aller pour…

| Besoin | Endroit |
|---|---|
| Modifier un build ou le texte de sa page | `leagues/<id>/builds/<build>/` |
| Corriger une récompense de campagne | `leagues/<id>/campaign.json` |
| Changer un conseil du compagnon | `src/poe2_builder/companion/advisor.py` |
| Noter un patch du jeu | `leagues/<id>/league.json` |
| Changer les couleurs, tailles ou espacements | `src/poe2_builder/site/web/styles/tokens.css` |
| Changer un bloc des pages | le fichier du même nom dans `web/styles/` et `web/scripts/` |
