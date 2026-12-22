// "Guide": using Exulux on your own, from the first character to the first build. It works without a character.
const GUIDE = (() => {
  const to = (page, label) => `<a href="#${page}">${label}</a>`, p = (...lines) => lines.map(l => `<p>${l}</p>`).join("");
  return [
    ["Start", "From a name to a first plan", `<ol>
      <li><b>Create your character</b> in ${to("builds", "Builds")}, with the same name as in game. If you already have it in Path of Building, start from its code.</li>
      <li><b>Give it your items.</b> Point at an item in game, press Ctrl+C, and paste it in ${to("gear", "Inventory")}. Then choose “Wear it”. Uniques are in the list there, ready to pick.</li>
      <li><b>Set your gems</b> in ${to("gems", "Skills")}, or read them from a screenshot of your skills.</li>
      <li><b>Take your passives</b> on the tree in ${to("passives", "Passives")}. Click one to open it, and take the whole way to it.</li>
      <li><b>Tick what you have done</b> in ${to("campaign", "Campaign")}. Rewards change your numbers and your passive points.</li>
      <li><b>Follow a build</b>, chosen in ${to("builds", "Builds")}. From then on, ${to("now", "Now")} tells you what to take next.</li></ol>`],
    ["While you play", "Following the game, checking what drops", p("Turn on “Follow my game” and Exulux reads the game's log file: your zone, your level and the passives you take. You confirm each change.",
      "Items, gems and runes are not in that file, so add them yourself.",
      `Found something? Paste it in ${to("gear", "Inventory")} before you throw it away. You see what you would win and lose, and whether you would still have the attributes your gems and items need.`,
      `${to("merchants", "Merchants")} gives you a text for the search box of a merchant: what your build wants lights up. ${to("loot", "Loot filter")} does the same on the ground.`)],
    ["Passives", "An order to follow", p("The list on the left is an order: the step that brings the most for each point comes first. Each step has the same number on the tree.",
      "“Take now” is what your free points pay for. “Then” is what comes after. Choose another act at the bottom of the window to see what the build takes there.",
      "Point at a step to light its path, or click it to go there. Search for a name or a stat, such as “spell damage”, to light every passive that has it.",
      "Some rewards of the campaign ask you to choose one option. They sit on the ring at the centre of the tree, and in the list under “Campaign choices”.")],
    ["Skills", "Trying supports without risk", p("Click a socket, then a support, or drag the support into the socket. The list only shows supports that work with the skill, and the percentage is what each one brings to it.",
      "“Not measured” means Path of Building sees no change. The gem may still do something useful, so read it.",
      "Nothing is saved until you choose “Keep these gems”, so try what you like.",
      "“How to play” says which skill to press, in which order, against packs, rare monsters and bosses. In a build you are planning, you write it yourself: a line that starts with a skill's name and a colon only shows in the acts that have that skill.")],
    ["Choose an item, or make one", "Uniques, bases and modifiers", p(`Choose a slot in ${to("gear", "Inventory")}. Every unique that fits is tried on your character, and the best comes first.`,
      "The gear to aim for in each act is gear you can find without trading: ordinary bases, and a few good modifiers. An item with two or three of them is already good.",
      "“Make a rare” lets you choose a base, then its modifiers and their tiers. Use it to see what to aim for.",
      "A modifier rolls inside a range, such as (20 to 25)%. Your item will land somewhere inside, so the gain is a range too.")],
    ["Screenshots", "Read on your PC, sent nowhere", p("Paste a screenshot with Ctrl+V in Inventory or Skills. It is read on your computer and sent nowhere. The game must be in English.",
      "For an item, Ctrl+C in game is always more reliable: it copies the exact text.",
      "Always compare the result with the picture. Tiers I, II and III of a support share one icon, so check them. When you correct an icon, Exulux remembers it.")],
    ["Find a build", "Three ways to get a goal", `<ul>
      <li><b>Import one.</b> In Path of Building for Path of Exile 2, open Import/Export Build, choose Generate, then Copy. Many guides give that code too, or a .build file for the game's Build Planner.</li>
      <li><b>Copy yours.</b> Start from your own character, then change the tree, gems and items freely. Your character does not move.</li>
      <li><b>Start from nothing</b>, and take passives one by one.</li></ul>
      ${p("A build made for the endgame is a poor guide at level 20. If its author gives one for each act, import each, and change the one you follow as you go.")}<p><a class="gbtn" href="#builds">Go to Builds</a></p>`],
    ["Make a build better", "What to try first", p("Open the build, then look at what Passives suggests and at “Improve first” in Inventory. Path of Building tries each option on your build, and Exulux sorts the results.",
      `In ${to("settings", "Settings")}, say what matters to you: damage, survival, or both. Also tick what usually happens in your fights, such as shocked enemies. Passives that need it count for nothing otherwise.`)],
    ["Runes and sockets", "Free power in your items", p(`Click an item in ${to("character", "Character")} and choose “Runes”. Give it the sockets it has in game, then a rune for each. Runes are sorted by what they bring you, compared with an empty socket.`,
      "If you paste an item that already has runes, Exulux finds them by their effect.",
      "Lines marked “Bonded” need something on your character that unlocks them. Otherwise they count for nothing.")],
    ["Uniques", "Same modifiers, other numbers", p("A unique always has the same modifiers. Only the numbers change, within a range. “Edit its values” sets yours.",
      "Some uniques are too new for Path of Building. Copy them with Ctrl+Alt+C instead of Ctrl+C: the game then adds the ranges.",
      "Lines marked “not counted by Path of Building” change nothing in the numbers here.")],
    ["What the numbers mean", "Compare, do not promise", p("Damage and hit pool come from Path of Building, a calculator made by players. The hit pool is how much damage you can take before you die.",
      `Use them to compare two choices, not as a promise. Some mechanics are not supported, and ${to("character", "Character")} lists what is left out.`,
      "After a game patch, Exulux warns you when its data is older than the game.")],
    ["Keep your builds", "History and copies", p(`Every change is in the history, on the right of ${to("character", "Character")}, and you can go back to any of them.`,
      `In ${to("settings", "Settings")}, “Save a copy” puts everything in one file, for another computer or just in case.`)],
  ];
})();
const guide = {
  part: 0,
  draw() {
    const [title, , text] = GUIDE[this.part], next = GUIDE[this.part + 1];
    $("gd-title").textContent = title;
    $("gd-text").innerHTML = `${text}<p class="gd-end">${app.me ? "" : `<a class="gbtn on" href="#characters">Create a character</a> `}${next ? act("guide", `Next: ${next[0]}`, this.part + 1, "gbtn") : ""}</p>`;
    $("gd-text").scrollTop = 0;
    document.querySelectorAll(".gd-list button").forEach((b, i) => b.setAttribute("aria-current", i === this.part));
  },
};
views.guide = {
  html: () => `<h1 class="away">How to use Exulux</h1>
    <section class="win"><h2 class="win-title">Guide</h2><div class="win-body"><ol class="gd-list">${GUIDE.map(([title, note], i) => `<li><button data-act="guide" data-v="${i}"><i class="tag">${i + 1}</i><span><b>${title}</b><small>${note}</small></span></button></li>`).join("")}</ol></div></section>
    <section class="win gd-main middle"><h2 class="win-title" id="gd-title" tabindex="-1"></h2><div class="win-body gd-text" id="gd-text"></div></section>`,
  show: () => guide.draw(),
};
actions.guide = i => {
  guide.part = i; guide.draw();
  $("gd-title").focus({ preventScroll: true });
  if (innerWidth <= 1150) $("gd-title").scrollIntoView();
};
