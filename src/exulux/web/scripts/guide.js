// "Guide": using Exulux on your own, from the first character to the first build.
const GUIDE = [
  ["Start", `<ol><li>Create your character with the same name as in game, on the <a href="#characters">characters page</a>. If you already have it in Path of Building, start from its code.</li>
    <li>Give it your items: hover an item in game, press Ctrl+C, and paste it on the <a href="#gear">Gear page</a>. Then choose “Wear it”. Uniques are in the list there, ready to pick.</li>
    <li>Set your gems on the <a href="#gems">Gems page</a>, or read them from a screenshot of your skills. Click passives on the <a href="#passives">Passives page</a> to take them.</li>
    <li>Tick the steps and rewards you already have on the <a href="#campaign">Campaign page</a>. Rewards change your numbers and your passive points.</li>
    <li>Choose a build to aim for on the <a href="#builds">Builds page</a>. From then on, the <a href="#now">Now page</a> tells you what to take next.</li></ol>`],
  ["While you play", `<p>Turn on “Follow my game” and Exulux reads the game's log file: your zone, your level and the passives you take. You confirm each change. Items, gems and runes are not in that file, so add them yourself.</p>
    <p>Found something? Paste it on the Gear page before you throw it away. The verdict shows what you would win and lose, and warns you if you would no longer have the attributes your gems and items need.</p>`],
  ["Passives", `<p>The list on the left is an order to follow: the step that brings the most for each point comes first. Each step has the same number on the tree. Bright green is what your points pay for now, dark green is for later, and gold is what you have.</p>
    <p>Point at a step to light its path, or click it to go there. Search for a name or a stat, such as “spell damage”, to light every passive that has it.</p>`],
  ["Gems", `<p>Click a socket, then a support, or drag the support into the socket. The list only shows supports that work with the skill, and the percentage is what each one brings to it. “Not measured” means Path of Building sees no change: the gem may still do something useful, so read it.</p>
    <p>Nothing is saved until you choose “Keep these gems”, so try what you like.</p>
    <p>Under the gems of each act, “How to play” says which skill to press, in which order, against packs, rare monsters and bosses. A planned build writes it with “Write how to play”: a line that starts with a skill's name and a colon only shows in the acts that have that skill.</p>`],
  ["Pick an item, or make one", `<p>On the Gear page, choose a slot. Every unique that fits is tried on your character, and the best comes first. “Make a rare” lets you choose a base, then its modifiers and their tiers: use it to see what to aim for.</p><p>“What to look for” shows the range each modifier can roll, such as (20 to 25)%, and its tier. Your item will land somewhere inside, so the gain is a range too.</p>`],
  ["Screenshots", `<p>On the Gear and Gems pages, paste a screenshot with Ctrl+V. It is read on your computer and sent nowhere. The game must be in English. For an item, Ctrl+C in game is always more reliable: it copies the exact text.</p>
    <p>Always compare the result with the picture. For gems, open your skills in game: Exulux reads the names and levels, and recognises each support by its icon. Tiers I, II and III share one icon, so check them. When you correct an icon, Exulux remembers it.</p>`],
  ["Find a build", `<p>You have three ways to get a goal.</p><ul><li><b>Import one.</b> In Path of Building for Path of Exile 2, use Import/Export Build, Generate, then Copy. Many guides also give that code, or a .build file for the game's Build Planner.</li>
    <li><b>Copy yours.</b> Start from your own character, then change the tree, gems and items freely. Your character does not move.</li><li><b>Start from nothing</b> and take passives one by one.</li></ul>
    <p>A build made for the endgame is a poor guide at level 20. If its author gives one per act, import each, and change your aim as you go.</p>`],
  ["Make a build better", `<p>Open the build, then look at what the Passives page suggests and “What to look for” on the Gear page. Path of Building tries each option on your build, and Exulux sorts the results.</p>
    <p>In Settings, say what matters to you: damage, survival, or both. Also tick what usually happens in your fights, such as shocked enemies. Passives that need it count for nothing otherwise.</p>`],
  ["Runes and sockets", `<p>Click an item on the Character page and choose “Runes”. Give it the sockets it has in game, then pick a rune for each. Runes are sorted by what they bring to your build, compared with an empty socket.</p>
    <p>If you paste an item that already has runes, Exulux finds them by their effect. Lines marked “Bonded” need something on your character that unlocks them. Otherwise they count for nothing.</p>`],
  ["Uniques", `<p>A unique always has the same modifiers. Only the numbers change, within a range. “Edit its values” sets yours.</p>
    <p>Some uniques are too new for Path of Building. Copy them with Ctrl+Alt+C instead of Ctrl+C: the game then adds the ranges. Lines marked “not counted by Path of Building” do nothing in the numbers here.</p>`],
  ["What the numbers mean", `<p>Damage and survival come from Path of Building, a calculator made by players. Survival is the effective hit pool: how much damage you can take before you die.</p>
    <p>Use them to compare two choices, not as a promise. Some mechanics are not supported, and the Character page lists what is left out. After a game patch, the top of the page warns you when the data is older than the game.</p>`],
  ["Keep your builds", `<p>Every change is in the history at the bottom of the Character page, and you can go back to any of them. In Settings, “Save a copy” puts everything in one file, for another computer or just in case.</p>`],
];
views.guide = {
  html: () => `<section class="manual"><h1>How to use Exulux</h1>${GUIDE.map(([title, text], i) => `<details${i ? "" : " open"}><summary>${title}</summary><div>${text}</div></details>`).join("")}</section>`,
};
