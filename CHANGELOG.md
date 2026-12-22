# Changelog

Versions follow [SemVer](https://semver.org): something new raises the middle number, a fix or new game data raises the last one. They do not follow the versions of the game.

## 2.1.2 (2026-12-22)

- Following the game: the level of a character whose name has accents was not read if you had typed the name without them.

## 2.1.1 (2026-12-22)

- Inventory: a weapon you paste, make or try can go in your second weapon set. Before, it could only go in the first.

## 2.1.0 (2026-12-22)

- New Loot filter page: one filter for all your characters, which follows the area you are in. Download it, save it in the game's folder or copy its text.
- New Merchants page: the texts to paste in the search box of a merchant, for your build and the act you choose. They were in Inventory before.
- Loot filter: Exulux writes a whole filter of its own for a build, which changes with each act. It shows the build's gear first, then currency, uniques, gems and gear of the kind the build wears, and hides the rest once the campaign is over. You can still keep the filter you use behind the build's lines.
- The installer is 39 MB instead of 140 MB, and the first start is faster: Exulux comes with its pictures already made.
- Updates only download what changed, a few MB most of the time. If the new version does not start, the one before comes back by itself.
- A download that was cut goes on where it stopped.
- The window opens where you left it, at the same size.
- A click is answered sooner while Exulux calculates pages in advance.

## 2.0.1 (2026-12-22)

- Changing page while Exulux opened, created or deleted a character could stop with an error. It now waits for the new character.
- Exulux opens faster: the portraits of the classes are no longer made again at each start.
- Faster: Path of Building no longer calculates what Exulux does not show. The numbers are the same.
- The pages of the open character are calculated in advance, behind what you ask for, so that most open at once.
- After a change, Inventory keeps its last answer on the page, marked “Updating”, until the new one is ready.

## 2.0.0 (2026-12-22)

- New look for the whole application, close to the screens of the game: the numbers and the acts stay at the bottom of every page, and you choose the size of the interface in Settings.
- Passives: the campaign rewards that ask for a choice are on the tree and can be chosen there, jewels show in their sockets, and Exulux says which jewel an empty socket wants, or which close socket is worth its points.
- Character: every number in the order of the game's own window, beside the goal of the act, the permanent rewards and the history. What you wear is now on the Inventory page.
- Inventory: the inventory of the game, for what you wear and for what to aim for. Open an item to see what to look for, the uniques and the runes that fit it, and paste an item from anywhere on the page to know if it is better.
- An item whose text gives its rarity twice, as some imported builds do, now has its name and its picture.
- A screenshot of the Skills panel where the sockets of the last skill are hidden no longer takes the supports of that skill out.
- Skills: your gems with their sockets in a line, supports you can drag, and the build act by act beside them.
- Now, Campaign and Builds: the act on the left, your way on the tree or the road in the middle, and what to do on the right. Your characters and your builds are on one page.
- The resistance penalty of the campaign follows your character: 10% more after each act, from its level, or from the zone you enter if Exulux follows your game. It stays as you set it if you change it.
- Pages fade into each other, and an item moves to the middle when you open it. Settings has a switch for animations, which starts with the choice made in Windows.
- Settings has two more switches: looking for new versions, and downloading the pictures Exulux lacks.
- Planned builds left out the resistance penalty of the campaign, so their resistances and effective hit pool were too high. Each act now counts its own penalty, and a new planned build starts with the one of the endgame, -60%. For a build saved before, set “Resistance penalty from the campaign” to -60% in its settings.

## 1.8.2 (2026-12-22)

- The gear of each act is gear you find without trading: ordinary rings, amulets and belts that vendors sell or monsters drop, never a base of the Atlas such as Biostatic Ring or Corona Amulet, and two to four good modifiers on each item, those that help the most. The complete build keeps its own gear.
- The skill bar has eight places, not seven.
- An item that came with the effect of a rune but not its socket lost that effect when a socket was added. Exulux now finds the rune back.
- The list of uniques and the verdict on a pasted item also counted the false gain of Maligaro's Virtuosity. The item stays in the list, without a number, and the page says why.

## 1.8.1 (2026-12-22)

- “Gear to aim for” no longer offers Maligaro's Virtuosity to a build that rerolls its critical hits. The gloves cancel that reroll, which Path of Building does not know: they showed up to three times the damage.
- Some uniques, such as The Auspex, have a space in the address of their picture, which made the request fail. They now show.

## 1.8.0 (2026-12-22)

- “Gear to aim for” shows, under each rare, the uniques that are as good by that act or make you much faster, with what they change and the lines Path of Building does not count. A unique of a build has a rare to take its place.
- The Gems page suggests skills outside the build: to move faster, for bosses and to stay alive. Some go in the second weapon set, such as Pounce with a talisman, to run maps as a Werewolf.
- Path of Building 0.27.0: it knows the new and changed uniques of 1.0, and calculates Toxic Growth, Necrotic Poison and Plague Bearer better.
- The guide of the Gems page fills your character: “I have it” on each skill gem and each support, one at a time as you find them, and “Take out” to go back. A support takes the place of its lesser version. The gems on your character, below, follow at once, and what you are trying there is kept.
- The Now page fits on about one screen: passives, gems and gear side by side. A gem for a later level is folded under “Later”. The Character, Gems and Gear pages are shorter too, and what you unfold stays open.
- The Now page advised the same gem once per act when a build changes its supports act by act. It now shows only the supports for your level, with the right number of sockets.
- The Gems page gave the level of the latest supports as the level of the gem: “from level 46” for a gem used since act 1.
- The Gems page shows the error when a calculation fails, instead of “Calculating”.
- Pages already calculated, and the list of characters, open at once while Path of Building calculates something else. They used to wait for it to finish.
- The page you are looking at is calculated first: pages you already left wait, and a change to your character goes before them.
- The campaign act by act is calculated almost twice as fast.
- Changing the level or another setting during a calculation waits for its turn. It could change the build being calculated, and give wrong numbers.
- The Gems page works again for a character with a gem that a patch removed from Path of Building. It used to say “Calculating” forever.
- When Path of Building has several gems with one name, such as Spark, Exulux always shows and saves the one you can find, not the one a unique triggers. It could change from one start to the next. The same goes for the bosses of a campaign zone, which were sometimes missing.
- The file of your characters has a format number. From this version on, Exulux refuses a file written in a newer format than its own, instead of risking damage to it.

## 1.7.1 (2026-12-21)

- The vendor search is also on the Now page, and follows the act the character is in: at level 10 it looks for what helps in act 1, not for what the finished build wants.

## 1.7.0 (2026-12-21)

- The Gear page gives search text for vendors and the stash: paste it in the game's search box and the magic and rare items with a modifier your build wants light up. Exulux picks, for each modifier, the shortest text no other modifier of the game contains, and gives one search for weapons and one for armour and jewellery, as the box takes 250 characters.
- The character page lists everything of the game's character panel: attributes and what your gear needs, life and mana regeneration, Energy Shield recharge, Rage, every defence (damage reduction, evasion, deflection, block, stun and ailment thresholds), the main skill's damage per use, speed, critical hits, area and mana cost, charges, ailment durations on you, movement speed and rarity.

## 1.6.0 (2026-12-21)

- The passives of each act are chosen with the gems and gear of that act, not those of the finished build: what helps most at level 15 comes first at level 15.
- More combat conditions in a build's settings: enemies poisoned, chilled, ignited or blinded; you are shapeshifted, Empowered, at maximum Rage, or use Power Charges. Path of Building counts no Rage unless told, so a build that keeps its Rage up (Druid, Warrior) now shows the damage it deals in combat.

## 1.5.0 (2026-12-21)

- Items copied in game have the values of the game. The game writes no quality line when quality is 0, and Path of Building then gave them 20% quality: about a fifth too much armour, evasion, energy shield and weapon damage.
- Quality can be entered by hand in “Edit its values”, for an item you improved without copying it again, or an item of a planned build. The card shows it as in game.
- The item card of What I wear reads like the game's tooltip with Alt held: item class, quality, damage, critical hit chance, attacks per second, defences, requirements, item level, then each modifier with its name, tier and tags, and its numbers followed by their range.
- Weapons show their damage, critical hit chance and attacks per second, in blue when their modifiers change them, as in game. Magic items show their full name.
- How to play: under the gems of each act, the order to press the skills against packs, rare monsters and bosses, and what to do when it goes wrong. A planned build writes it in a form; each act only shows the lines of the skills it has. Changing the text computes nothing again.

## 1.4.1 (2026-12-21)

- Exulux uses about half the memory: around 470 MB instead of 900 MB after a few pages. Path of Building's leftovers are cleared before each build is loaded, and the game's textures are let go once their icons are written.
- Pages already seen open at once after Exulux is closed and opened again: their results are kept on disk until the build, Exulux or Path of Building changes. Loading a build is also about 15% faster.

## 1.4.0 (2026-12-20)

- The numbers are counted against a boss of the campaign or maps, which scales with your level, instead of a pinnacle boss of level 82. Settings lets you choose normal monsters, bosses or pinnacle bosses, and every page with numbers says what they assume.
- Jewel sockets are named after the notable next to them, with a link that opens the tree on them. A jewel socket in the passives of an act, and on the tree, says which jewel to put in it, with its modifiers and a trade search.
- Each passive and ascendancy point of the campaign shows what it brings in damage and survival.
- The Passives page explains weapon set points.
- Skill gems in the build of each act are no higher than the uncut gems that can drop by then. The Gems page says how far they go, where that uncut gem drops, and what 20% quality adds to your main skill.
- The Gear page saves a loot filter named Exulux: the bases and runes to aim for stand out act by act, by area level, in front of the filter you use now.
- Each item to aim for has a link to the official trade site, searching its kind of item with most of its modifiers, from the bottom of their range.

## 1.3.0 (2026-12-20)

- Your build, act by act. Choose an act on the Campaign, Passives, Gems or Gear page, and all of them show what to have by the end of it.
- The Gear page opens on the gear to aim for, even when you own nothing yet: for each slot, a base you can wear by then, the modifiers to look for with their range, the runes, and the important numbers next to yours. The Character page stays what you wear now.
- The Gems page lists the skills and supports of the act, and what you still miss.
- The Passives page numbers the passives of the act on the tree, keeps the ones of earlier acts marked, and adds the ascendancy passives after each trial.
- The ascendancy tree is no longer empty for a character who has not ascended. It shows the one of your target build, or any other of your class, and taking its first passive chooses it.
- Each act only asks for what can drop by then: two supports per skill in act 1, a third for your main skill in act 2, a fourth in act 4, supports of the level that drops, skills and Spirit you can have, and lesser runes first. A support that comes later is replaced by its lesser version until then.
- The Gems page says which Jeweller's Orb opens a socket and where it starts to drop. Supports and skills you cannot find yet come last, and the supports retired in 1.0 are no longer offered.
- Each gem of an act shows the level it needs, and the Gems page warns when an act has more skills to press than the 7 keys of the skill bar. Persistent skills need no key.
- Rings, amulets, belts and weapons keep the line of their base (the resistance of a Sapphire Ring, the charm slots of a belt) when an item is written as text, so the numbers count it. Items show their Armour, Evasion and Energy Shield: the gear to aim for gives the total from the lowest to the highest rolls, next to the fixed value of the base.
- A quiver is no longer lost when the bow comes after it in a build.

## 1.2.0 (2026-12-20)

- Combos count. A skill with several hits (Boneshatter's strike then its shockwave, Snipe's arrow then its explosion) shows each of them on the Gems page. The strongest counts for all advice, and you can choose another.
- New combat situations in Settings: frozen, heavy stunned or bleeding enemies, and Overgrown plants.
- Jewels: every socket you take on the tree appears with your gear. Put a jewel in it, make one, or see which modifiers to look for.
- Choose your ascendancy in Settings. The Passives page then says in which order to take its passives, trial after trial, even without a build to aim for.
- For each rare you wear, the Gear page names the modifier that helps you least: the one to mark before reforging.

## 1.1.1 (2026-12-20)

- Duelist, Shadow, Witch and Ranger characters can take passives again, and refunding one no longer removes the rest of their tree.

## 1.1.0 (2026-12-20)

- Every passive of the tree shows its icon and frame, dimmed until you take it, as in the game.
- You can go back a level from the top of the page.
- New Gems page: a skill with its sockets around it, and every gem with its picture. Click or drag a support and see the damage change. Only supports that work are offered, most useful first.
- The Gear page is now an item bank: every unique and base with its picture, tried on your character. Make your own rare by choosing its modifiers and their tiers.
- The Campaign page is now a road, act by act: where to go, what to focus on, tips for the last boss, and the passives, gems and gear your build needs in each act.
- Read your gems from a screenshot of the Skills panel: names, levels, and each support recognised by its icon. You check the result next to your own picture, and Exulux remembers what you correct. Items can be read from a screenshot too. Everything happens on your computer, and the game must be in English.
- Supports show the same round icon as in the game.
- Pages are in a new order. Gear opens on what to look for, and every page but the first starts higher.
- The passive tree fills the window, or the whole screen. A list beside it says what to take now, what comes next and why, and the same steps are numbered on the tree. Characters without a build to aim for get suggestions too. Search lights every passive with a name or a stat.
- “What to look for” shows the range and tier of each modifier, the gain from its lowest roll to its highest, and its other tiers.
- Exulux tells you when a new version is out. One click downloads it, checks it, installs it and opens Exulux again. “Look for a new version” is in Settings.
- Pictures come back by themselves after a network failure.

## 1.0.0 (2026-12-19)

First version of Exulux.

- A Windows program in its own window, with Path of Building inside.
- As many characters as you want, of any class, and the builds you plan for each class.
- What to take next: passives, gems and gear, with the gain of each calculated by Path of Building.
- Paste an item from the game to know if it is better than yours.
- Sockets and runes: see them, change them, and sort every rune by what it brings to your build.
- Uniques keep their modifiers, and their values stay in their range.
- Campaign rewards, and an optional reading of the game log for your zone, level and passives.
- Import a Path of Building code or a .build file, export for the game, history, and a copy of all your builds.
- A guide inside the program.
