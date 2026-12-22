// The build to follow, as it should be at the end of each act. One act is chosen for the whole application:
// the Campaign, Passives, Gems and Gear pages all show the same one.
const goal = {
  // act: number, 0 for the complete build, null until we know. picked: the player chose it, so every page follows
  act: null, picked: false, who: null, data: new Map(),

  follows: () => app.me.plan || app.me.target,
  words: act => act ? `by the end of act ${act}` : "in the complete build",
  // The act of the character's level. Past the campaign: the complete build
  mine: () => app.over.acts.find(a => app.me.level <= a.levels[1])?.act ?? 0,

  reset() {
    const key = `${app.me.id} ${app.me.target?.key ?? ""}`;
    if (this.who !== key) { this.who = key; this.act = null; this.picked = false; this.data.clear(); }
    if (app.me.plan) this.data.clear(); // a planned build can have changed since
  },
  async load() {
    this.reset();
    this.act ??= this.mine();
    if (!this.follows()) return null;
    const act = this.act, who = this.who;
    if (!this.data.has(act)) {
      const found = await request(`goal?id=${app.me.id}&act=${act}`);
      if (who !== this.who) return null;
      Object.assign(B.gems, found.gems);
      this.data.set(act, found);
    }
    return act === this.act ? this.data.get(act) : null;
  },

  tabs(now) { // now: label of a first choice that is not an act
    if (!app.over.acts.length) return "";
    const tab = (v, label, note) => `<button data-act="goal-act" data-v="${value(v)}" aria-pressed="${v === (now && plan.act === null ? "now" : this.act)}"><b>${label}</b>${note ? `<small>${note}</small>` : ""}</button>`;
    return `<div class="act-tabs goal-tabs" role="group" aria-label="Part of the build">${now ? tab("now", now) : ""}${app.over.acts.map(a => tab(a.act, `Act ${a.act}`, `Level ${a.levels[1]}`)).join("")}${
      tab(0, "Final", this.level() ? `Level ${this.level()}` : "")}</div>`;
  },
  level: () => app.me.plan ? app.me.level : app.me.target?.level,

  // --- Gear page: the gear to aim for, next to what the character wears ---
  item: slot => goal.data.get(goal.act)?.stage.items.find(i => i.slot === slot),
  own: slot => app.me.plan ? null : equipment.find(slot),
  range: m => m.affixes?.length === 1 ? ranged(m.affixes[0].range) : m.line,

  stats(g) {
    const row = ([key, label, unit = ""]) => {
      const want = g.stage.stats[key] ?? 0, have = app.me.stage.stats[key] ?? 0;
      return want || have ? `<tr><th scope="row">${label}</th><td>${fmt(want)}${unit}</td>${app.me.plan ? "" : `<td class="${have >= want ? "up" : "down"}">${fmt(have)}${unit}</td>`}</tr>` : "";
    };
    return `<table class="goal-stats"><thead><tr><th scope="col">Important numbers</th><th scope="col">Aim for</th>${app.me.plan ? "" : "<th scope=\"col\">You have</th>"}</tr></thead><tbody>${[["Life", "Life"], ["EnergyShield", "Energy Shield"],
      ["FireResist", "Fire resistance", "%"], ["ColdResist", "Cold resistance", "%"], ["LightningResist", "Lightning resistance", "%"], ["ChaosResist", "Chaos resistance", "%"],
      ["Armour", "Armour"], ["Evasion", "Evasion"], ["TotalEHP", "Effective hit pool"], ["CombinedDPS", "Damage per second"]].map(row).join("")}</tbody></table>
      ${g.act ? `<p class="hint wide">Resistances count a campaign penalty of ${g.penalty}%. Only the one of act 5 was checked in game.</p>` : ""}${counted()}`;
  },

  piece(i) {
    const mine = this.own(i.slot), label = equipment.label(i.slot), runes = i.sockets?.runes.filter(r => r !== "None") ?? [];
    return `<li><button class="pic" data-act="find-slot" data-v="${value(i.slot)}" aria-label="${esc(label)}, only this slot">${i.art ? `<img src="${ASSETS}/items/${esc(i.art)}" alt="">` : ""}</button>
      <div><h3>${esc(label)}</h3><p class="base"><b class="${i.rarity}">${esc(i.rarity === "UNIQUE" ? itemName(i) : i.base)}</b>${i.level > 1 ? `<small>level ${i.level}</small>` : ""}</p>
      ${equipment.defences(i, true)}${i.implicits.length > (i.runeLines ?? 0) ? `<ul class="goal-fixed">${i.implicits.slice(i.runeLines ?? 0).map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${i.mods.length ? `<ul class="goal-mods">${i.mods.map(m => `<li class="mod">${esc(this.range(m))}</li>`).join("")}</ul>` : ""}
      ${runes.length ? `<p class="runes">${[...new Set(runes)].map(r => `${i.sockets.art?.[r] ? `<img src="${ASSETS}/items/${esc(i.sockets.art[r])}" alt="">` : ""}${esc(r)}${runes.filter(x => x === r).length > 1 ? " ×2" : ""}`).join(" ")}</p>` : ""}
      ${i.trade ? `<p><a class="link" href="${esc(i.trade)}" target="_blank" rel="noopener">Search the trade site</a></p>` : ""}
      ${i.slot.startsWith("Jewel ") ? `<p>${act("goal-socket", "Show the socket on the tree", +i.slot.slice(6), "link")}</p>` : ""}
      ${app.me.plan ? "" : `<p class="worn">${mine ? `You wear <b class="${mine.rarity}">${esc(itemName(mine))}</b>` : "You wear nothing here yet."} ${act("goal-found", mine ? "Replace it" : "Add what I found", i.slot, "link")}</p>`}<div data-instead="${esc(i.slot)}"></div></div></li>`;
  },

  // What can take the place of the item to aim for: uniques as good as the rare, or a rare when the build has a unique
  gains: x => [["dps", "damage"], ["ehp", "survival"], ["speed", "movement speed"]].map(([k, label]) => [Math.round((x[k] ?? 0) * 100), label]).filter(([n]) => n)
    .map(([n, label]) => `<span class="${n > 0 ? "up" : "down"}">${n > 0 ? "+" : "\u2212"}${Math.abs(n)}% ${label}</span>`).join(" "),
  instead(slot, u) {
    const mods = lines => `<ul class="goal-mods">${lines.map(l => `<li class="mod">${esc(l)}</li>`).join("")}</ul>`;
    const rare = u.rares[slot];
    return (u.uniques[slot] ?? []).map(x => fold(`unique ${x.name}`, `Or <b class="UNIQUE">${esc(x.name)}</b>`, `${mods(x.lines)}
        ${x.uncounted.length ? `<p class="hint">Path of Building does not count: ${esc(x.uncounted.join(". "))}.</p>` : ""}`)
        + `<p class="gains">${this.gains(x)} <small>${esc([x.base, x.level > 1 ? `level ${x.level}` : "", x.fresh ? "new this league" : "", x.source ?? ""].filter(Boolean).join(", "))}</small></p>`).join("")
      + (rare?.lines.length ? fold(`rare ${slot}`, `Or a rare <b class="RARE">${esc(rare.base)}</b>`, mods(rare.lines)) + `<p class="gains">${this.gains(rare)}</p>` : "");
  },
  async showInstead() {
    const act = this.act, u = await request(`goal-uniques?id=${app.me.id}&act=${act}`).catch(() => null); // the gear stays useful without it
    if (!u || act !== this.act) return;
    for (const box of document.querySelectorAll("[data-instead]")) box.innerHTML = this.instead(box.dataset.instead, u);
  },

  gear(g) {
    const order = [...equipment.SLOTS.map(s => s[1]), ...g.stage.items.map(i => i.slot).filter(s => s.startsWith("Jewel "))];
    const all = order.map(s => g.stage.items.find(i => i.slot === s)).filter(Boolean), some = finder.slot ? all.filter(i => i.slot === finder.slot) : all;
    const focus = app.over.acts.find(a => a.act === g.act)?.focus ?? [];
    const small = i => /^(Flask|Charm) /.test(i.slot), list = l => `<ul class="goal-gear">${l.map(i => this.piece(i)).join("")}</ul>`;
    return `${finder.slot ? "" : `<div class="goal-top"><div>${this.stats(g)}</div>${focus.length ? `<div><h3>Focus on this first</h3><dl class="focus">${focus.map(f => `<dt>${esc(f.what)}</dt><dd>${esc(f.why)}</dd>`).join("")}</dl></div>` : ""}</div>`}
      ${some.length ? list(some.filter(i => finder.slot || !small(i))) + (!finder.slot && some.some(small) ? fold("small-gear", "Flasks and charms", list(some.filter(small))) : "") : `<p>${esc(g.name)} has nothing in this slot by then.</p>`}
      <p class="hint wide">These items are examples to aim for, not exact drops. Look for these modifiers on your finds: an item with two or three of them is already good. The ranges are those of the tier to aim for at level ${g.level}.</p>`;
  },

  async showGear(box) {
    box.innerHTML = `${finder.head()}${this.follows() ? this.tabs() : ""}<div id="goal-gear"><p class="loading">Preparing the gear of this act</p></div>`;
    if (!this.follows()) { $("goal-gear").innerHTML = `<p class="wide">Aim for a build, and this page shows the gear to have at the end of each act, even before you own anything.</p><p><a class="button" href="#builds">Choose a build</a></p>`; return; }
    try {
      const g = await this.load();
      if (g && $("goal-gear")) {
        box.innerHTML = `${finder.head()}${this.tabs()}<div id="goal-gear">${this.gear(g)}</div>${finder.slot ? "" : `<section class="loot" id="vendor"></section><section class="loot" id="loot"></section>`}`; finder.slots();
        this.showInstead();
        if (!finder.slot) { fill("vendor", "vendor-search", r => this.vendor(r)); fill("loot", "filters", list => this.loot(list)); }
      }
    } catch (e) { if ($("goal-gear")) $("goal-gear").innerHTML = `<p class="down">${esc(e.message)}</p>`; }
  },

  // The jewel the build puts in a socket of the tree, at the end of an act
  jewel(id, act, card = false) {
    const g = this.data.get(act);
    if (!g) return `<p class="hint">Reading the jewel for this socket</p>`;
    const i = g.stage.items.find(x => x.slot === `Jewel ${id}`);
    if (!i) {
      const from = app.over.drops?.jewels?.[0]?.[0];
      return `<p class="hint">${from ? `Jewels drop from level ${from} areas. Take the socket now, and put a jewel in it when you find one.` : "The build puts no jewel here yet."}</p>`;
    }
    return `<div class="jewel-in"><p>Put in it: <b class="${i.rarity}">${esc(i.rarity === "UNIQUE" ? itemName(i) : `${i.base}, rare`)}</b></p>
      ${i.mods.length ? `<ul class="goal-mods">${i.mods.map(m => `<li class="mod">${esc(this.range(m))}</li>`).join("")}</ul>` : ""}
      <p class="hint">Two of these modifiers already make it good.${card ? "" : " The gain above counts this jewel."}${i.trade ? ` <a class="link" href="${esc(i.trade)}" target="_blank" rel="noopener">Search the trade site</a>` : ""}</p></div>`;
  },

  // Text for the search box of vendors and the stash: lights up the items with a modifier the build wants
  vendor: r => r.searches.length ? fold("vendor", "Vendor search", `<p class="wide">Paste it in the search box of a vendor or of your stash: the magic and rare items of the right kind with a modifier this build wants${r.act ? ` by the end of act ${r.act}` : ""} light up. The rest stays dark.</p>
    ${r.searches.map(x => `<div class="vendor-search"><p><b>${esc(x.label)}</b></p><p class="row"><input readonly value="${esc(x.text)}" aria-label="Search text for ${esc(x.label.toLowerCase())}">${act("copy", "Copy", x.text)}</p>
      ${x.missed.length ? `<p class="hint wide">Left out to fit in the box: ${esc(x.missed.join(", ").replaceAll("#", "N"))}.</p>` : ""}</div>`).join("")}
    <p class="hint wide">It looks for the kind of modifier, not its value: check the roll on the item. In game, the box takes 250 characters.</p>`) : "",

  // Loot filter of the whole build, saved in the game's folder
  loot: list => fold("loot", "Loot filter", `<p class="wide">Exulux can save a filter named Exulux that makes the bases and runes of this page stand out, act by act, then keeps the filter you use now for everything else. In game: Options, Game, Item Filter, then choose Exulux.</p>
    <form data-form="loot" class="fields"><label>Then keep <select name="base">${options([...list.map(f => [f.id, f.name]), ["", "Nothing else: the game shows the rest as usual"]], list[0]?.id ?? "")}</select></label>
    <p><button class="button">Save the loot filter</button></p></form>
    <p class="hint wide">Filters chosen on the website are only here once the game has downloaded them. Save again after you change your build or your filter.</p>`),

  showGems: () => aims.show(), // the Skills page, in gems.js
};
actions["goal-act"] = async act => {
  if (act === "now") { goal.picked = false; plan.act = null; await plan.load(); }
  else {
    goal.act = act; goal.picked = true;
    if (app.view === "passives") await plan.showAct(act);
    if (app.view === "gems") await goal.showGems();
    if (app.view === "gear") await goal.showGear($("finder-panel"));
  }
  document.querySelector(`[data-act="goal-act"][data-v='${JSON.stringify(act)}']`)?.focus({ preventScroll: true });
};
actions["goal-found"] = slot => look(() => { finder.slot = slot; finder.mode = "paste"; finder.view = "list"; finder.slots(); });

// Opens the passive tree on a jewel socket
actions["goal-socket"] = async id => {
  location.hash = "#passives";
  for (let i = 0; i < 50 && !$("tree-view"); i++) await new Promise(r => setTimeout(r, 100));
  if ($("tree-view")) tree.goTo(id);
};

actions.loot = async (v, form) => {
  document.body.setAttribute("aria-busy", "true");
  say("Saving the loot filter: Exulux prepares the gear of every act");
  try {
    const done = await send("loot-filter", { base: new FormData(form).get("base") });
    say(`Saved ${done.path}. Choose Exulux in the game's options.`);
  } catch (e) { say(e.message, true); }
  finally { document.body.removeAttribute("aria-busy"); }
};


actions.copy = async (text, button) => {
  try { await navigator.clipboard.writeText(text); say("Copied. Paste it in the game with Ctrl+V."); }
  catch { button.previousElementSibling?.select(); say("Select the text and copy it with Ctrl+C.", true); }
};
