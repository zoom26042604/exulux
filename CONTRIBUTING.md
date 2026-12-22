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

## Version numbers

`MAJOR.MINOR.PATCH`, as in [SemVer](https://semver.org). SemVer is written for libraries, so here is what it means for a program:

| Number | When | Example |
|---|---|---|
| `PATCH` | a fix, or new game data: a patch, a hotfix, a newer Path of Building | 1.1.0 to 1.1.1 |
| `MINOR` | the player can do something new, a page changes place, or a new league is supported | 1.1.1 to 1.2.0 |
| `MAJOR` | characters saved by the new version cannot be opened by the old one, or the program is rebuilt | 1.2.0 to 2.0.0 |

- The highest change decides, and the numbers after it go back to 0.
- The number says nothing about the game: Exulux 1.1 is not Path of Exile 2 1.1. The league and the game version are shown in the program.
- Changes wait under `## Unreleased` in `CHANGELOG.md`, and go out together. A bug that gives wrong numbers or loses data goes out alone, at once.
- A published number is never reused. If a version is bad, the next one fixes it.

## Publishing a version

1. On `dev`: raise `version` in `pyproject.toml` (`uv version --bump minor` or `patch`) and write the section with the same number in `CHANGELOG.md`.
2. Open a pull request from `dev` to `main`, and merge it with a merge commit.
3. GitHub runs the tests, builds the installer and publishes `v<version>`. Without a new number, it publishes nothing.

Players see the new version in the application by the next day. It is published with its installer and with its files one by one (`Exulux-Files-*`), so that an installed Exulux only downloads those that changed.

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

Also write the `campaign.json` of the new league. Without it, the application works but does not count rewards. Its `drops` part holds the first area level of support sockets, support levels, skills, jewels, charms and runes: check it each league, because the goals of each act come from it.

## Layout

```
leagues/<id>/          league.json (dates, patches, tree and PoB versions), campaign.json (rewards, and the road act by act), extras.json (skills worth trying outside a build), loot.json (item names the loot filter needs)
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
| Change a piece of advice | `app/advice.py`; how PoB measures it: `app/advisor.py` |
| Change what a build asks for at each act | `app/goals.py` |
| Change how a character is modified and saved | `app/changes.py` |
| Change imports, exports and copies of builds | `app/copies.py` |
| Change what is calculated in advance | `app/ahead.py`; the order of calculations: `app/worker.py` |
| Change how the game's log is followed | `app/follow.py`; reading the file: `app/game_log.py` |
| Change how gems and items are tried | `app/trials.py`; how PoB measures them: `app/workshop.py` |
| Change how Exulux updates itself | `app/release.py` (what to download), `app/patch.py` (only the files that changed, and going back), `packaging/pack.py`, `web/scripts/update.js`, `packaging/installer.iss` (the whole installer, `/update=yes`) |
| Change how screenshots are read | `app/screenshot.py` (text, items), `app/skill_panel.py` (the Skills panel and its icons) |
| Correct a campaign reward or a step of the road | `leagues/<id>/campaign.json` |
| Suggest a skill outside the builds | `leagues/<id>/extras.json`, rules in `app/options.py` |
| Correct a name or a colour of the loot filter | `leagues/<id>/loot.json`, `app/lootfilter.py` |
| Correct when something starts to drop | `drops` in `leagues/<id>/campaign.json` |
| Change a page | the file of the same name in `web/scripts/` |
| Change colours, sizes or spacing | `web/styles/tokens.css` |
| Change the guide | `web/scripts/guide.js` |

`app/service.py` puts these parts together into `App`, which the server calls. What they share, such as the thread of Path of Building and the results already known, is in `app/core.py`.

## Rules

- Numbers come from Path of Building, never from a formula written again. What it does not support is reported.
- We drive Path of Building, we do not modify it.
- No league, tree or PoB version hard-coded.
- The application changes nothing in the game.
- Test builds are our own, never someone else's.

## Results kept on disk

`app/diskcache.py` keeps what PoB computed in `results.db`, next to the pictures (`%LOCALAPPDATA%/Exulux/cache/app` once installed, `output/app` from the sources). Its key holds the version of Exulux, the league, the PoB commit and the campaign data; from the sources, also the date of the code. Deleting the file is always safe.
