# Exulux

A build companion for **Path of Exile 2**, from the first zone to the endgame. It keeps your characters, tells you what to take next, and
checks if the item you just found is better than yours. Every number comes from
[Path of Building](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2), which runs inside.

The name is Latin: *exul*, the exile, and *lux*, the light.

## Install

Windows 10 or 11, 64-bit. Download `Exulux-Setup-….exe` from the [latest release](https://github.com/zoom26042604/exulux/releases/latest) and run it.
No administrator rights needed.

Windows may say the publisher is unknown, because the program is not signed. Choose “More info”, then “Run anyway”. Each release has a
`.sha256` file if you want to check the download.

The **Guide** page inside the program explains the rest.

## What it does

| Page | What it tells you |
|---|---|
| Now | what to do next: passives, gems and gear, and the rewards left in your zone |
| Campaign | the road act by act: where to go, the rewards to pick up, and what the last boss does |
| Character | every number in the order of the game's own window, beside what your build has by then |
| Inventory | what you wear and what to aim for; if an item copied from the game, or read from a screenshot, is better than yours; uniques, runes, and rares you make yourself |
| Skills | your gems and their supports, what each support brings, and the gems of the build act by act; yours can be read from a screenshot |
| Passives | the whole tree, with numbered steps, the choices of the campaign, and the jewels to look for |
| Builds | your characters and the builds you plan, from nothing, a copy, a Path of Building code or a .build file, with a history you can go back in |

## Your data

Everything stays on your computer, in `%LOCALAPPDATA%\Exulux`. Updating or uninstalling does not touch it. Exulux goes online for two things:
item pictures, from [RePoE](https://repoe-fork.github.io/poe2/), and the latest version, from GitHub. A new version is only downloaded if you agree (before that, only the list of its files, to say how much there is to download), and only installed if it is exactly what was published.
Settings has a switch for each, if you want Exulux to ask for nothing by itself.
Screenshots are read on your computer, by the text recognition of Windows.

“Follow my game” is off until you turn it on. It reads the game's log file, skips the chat, and never touches the game.

## Work on it

You need [uv](https://docs.astral.sh/uv/) and git. See [CONTRIBUTING.md](CONTRIBUTING.md) for branches, versions and code layout.

```bash
uv sync
uv run exulux setup    # downloads the right version of Path of Building
uv run exulux play     # opens Exulux in the browser
uv run pytest
```

## Credits

Exulux is under the [MIT licence](LICENSE). It is not affiliated with or endorsed by Grinding Gear Games. Path of Exile 2 and its art belong to them.

Calculations: Path of Building Community, MIT. Its code is not in this repository: `exulux setup` downloads it, and the installer includes a
copy of the parts it needs, with its licence. The licences of everything else inside the installer are in its `licenses` folder. Item pictures: RePoE.
Fonts: Hanken Grotesk and Alegreya Sans, OFL.
[Fontin](https://www.exljbris.com/fontin.html), the font of the game, is used when you have it: put `Fontin-Regular.ttf`, `Fontin-Bold.ttf` and
`Fontin-SmallCaps.ttf` in `%LOCALAPPDATA%\Exulux\fonts`. Its licence does not allow us to include it.
