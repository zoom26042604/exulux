# Working on Exulux

Everything in the repository is in English: code, comments, messages, commits, pull requests and documentation.

## Branches

| Branch | Role |
|---|---|
| `main` | published versions. Never push to it directly |
| `dev` | work in progress, always in working order |
| `feat/…` | something new, e.g. `feat/loot-filter` |
| `fix/…` | a fix, e.g. `fix/rune-limit` |
| `data/…` | the game changed: patch, league, Path of Building, e.g. `data/1.0.0d` |

A branch starts from `dev` and comes back to it through a pull request. Tests run on it automatically.

Commit messages are short and start with a verb: `Add a loot filter`, `Fix the rune limit on body armours`.

## Publishing a version

1. On `dev`: raise `version` in `pyproject.toml` (`uv version --bump minor` or `patch`) and write the section with the same number in `CHANGELOG.md`.
2. Open a pull request from `dev` to `main`, and merge it with a merge commit.
3. GitHub runs the tests, builds the installer and publishes `v<version>`. Without a new number, it publishes nothing.

Players see the new version in the application by the next day.

To build the installer on your computer, with [Inno Setup 6](https://jrsoftware.org/isinfo.php): `uv run python packaging/build.py`.

## When the game changes

**A patch comes out.** Add it to `patches` in `leagues/<id>/league.json`, then:

```bash
uv run exulux update                             # tries the latest Path of Building on your builds: broken, changed, intact
uv run exulux update --commit <commit> --accept  # adopts it
```

**A league ends.**

```bash
uv run exulux league close --end 2027-04-20
uv run exulux league new 1.1 "Name" --start 2027-04-30 --tree 1_1
```

Also write the `campaign.json` of the new league. Without it, the application works but does not count rewards.

## Layout

```
leagues/<id>/          league.json (dates, patches, tree and PoB versions), campaign.json (rewards, and the road act by act)
src/exulux/
  pob/                 Path of Building: installation, engine, passive tree
  builds/              .build files, import, share codes, tiers, values, runes, comparison between PoB versions
  sheet/               sheet of a build: data read from PoB, and pictures
  app/                 the application: window, local server, characters, advice, campaign, game log, updates
  web/                 the interface: one file per block in scripts/ and styles/, assembled in the order of app/server.py
  cli.py, league.py, paths.py
packaging/             Windows program and installer, licences of what it includes
tests/                 same layout as src/exulux/
vendor/, output/       downloaded or generated, never tracked
```

| To… | Go to |
|---|---|
| Change a piece of advice | `app/advisor.py` |
| Change how gems and items are tried | `app/workshop.py` |
| Change how screenshots are read | `app/screenshot.py` |
| Correct a campaign reward or a step of the road | `leagues/<id>/campaign.json` |
| Change a page | the file of the same name in `web/scripts/` |
| Change colours, sizes or spacing | `web/styles/tokens.css` |
| Change the guide | `web/scripts/guide.js` |

## Rules

- Numbers come from Path of Building, never from a formula written again. What it does not support is reported.
- We drive Path of Building, we do not modify it.
- No league, tree or PoB version hard-coded.
- The application changes nothing in the game.
- Test builds are our own, never someone else's.
