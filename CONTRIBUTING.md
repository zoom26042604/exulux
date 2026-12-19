# Travailler sur Exulux

## Branches

| Branche | Rôle |
|---|---|
| `main` | les versions publiées. On n'y pousse jamais directement |
| `dev` | le travail en cours, toujours en état de marche |
| `feat/…` | une nouveauté, ex. `feat/loot-filter` |
| `fix/…` | une correction, ex. `fix/rune-limit` |
| `data/…` | le jeu a changé : patch, league, Path of Building, ex. `data/1.0.0d` |

Une branche part de `dev` et y revient par une *pull request*. Les tests s'y lancent tout seuls.

## Publier une version

1. Sur `dev` : monter `version` dans `pyproject.toml` (`uv version --bump minor` ou `patch`) et écrire la section du même numéro dans `CHANGELOG.md`.
2. Ouvrir une *pull request* de `dev` vers `main`, et la fusionner avec un *merge commit*.
3. GitHub lance les tests, fabrique l'installateur et publie `v<version>`. Sans nouveau numéro, il ne publie rien.

Les joueurs voient la nouvelle version dans l'application le lendemain au plus tard.

Pour fabriquer l'installateur sur son ordinateur, avec [Inno Setup 6](https://jrsoftware.org/isinfo.php) : `uv run python packaging/build.py`.

## Quand le jeu change

**Un patch sort.** L'ajouter à `patches` dans `leagues/<id>/league.json`, puis :

```bash
uv run exulux update                             # essaie le dernier Path of Building sur tes builds : cassés, modifiés, intacts
uv run exulux update --commit <commit> --accept  # l'adopte
```

**Une league se termine.**

```bash
uv run exulux league close --end 2027-04-20
uv run exulux league new 1.1 "Nom" --start 2027-04-30 --tree 1_1
```

Écrire aussi le `campaign.json` de la nouvelle league. Sans lui, l'application marche, mais ne compte pas les récompenses.

## Organisation

```
leagues/<id>/          league.json (dates, patchs, versions de l'arbre et de PoB), campaign.json (récompenses)
src/exulux/
  pob/                 Path of Building : installation, moteur, arbre passif
  builds/              fichiers .build, import, codes de partage, tiers, valeurs, runes, comparaison entre versions de PoB
  sheet/               fiche d'un build : données lues dans PoB, et images
  app/                 l'application : fenêtre, serveur local, personnages, conseils, campagne, journal du jeu, mises à jour
  web/                 l'interface : un fichier par bloc dans scripts/ et styles/, assemblés dans l'ordre de app/server.py
  cli.py, league.py, paths.py
packaging/             programme et installateur Windows
tests/                 même découpage que src/exulux/
vendor/, output/       téléchargé ou fabriqué, jamais versionné
```

| Besoin | Endroit |
|---|---|
| Changer un conseil | `app/advisor.py` |
| Corriger une récompense de campagne | `leagues/<id>/campaign.json` |
| Changer une page | le fichier du même nom dans `web/scripts/` |
| Changer les couleurs, tailles ou espacements | `web/styles/tokens.css` |
| Changer le guide | `web/scripts/guide.js` |

## Règles

- Les chiffres viennent de Path of Building, jamais d'une formule réécrite. Ce qu'il ne gère pas est signalé.
- On pilote Path of Building, on ne le modifie pas.
- Aucune version de league, d'arbre ou de PoB en dur dans le code.
- L'application ne modifie rien dans le jeu.
- Les textes de l'interface sont en anglais, les commentaires en français.
