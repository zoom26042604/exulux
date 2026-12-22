// "Inventory": what the character wears or what to aim for, one item opened beside what could take its place, and the tools for a find.
// For a planned build, the complete build is the one that can be changed. Its other acts are calculated from it.
const bag = {
  mode: null, item: null, tool: null, before: null, beside: null, rival: null, edit: false, // before: the tool to go back to
  words: "", wearable: true, more: 0, SHOWN: 48,

  wearing: () => app.me.plan ? !hud.act() : bag.mode === "worn",
  goal: () => goal.data.get(hud.act()),
  items: () => bag.wearing() ? stage().items : bag.goal()?.stage.items ?? [],
  at: slot => bag.items().find(i => i.slot === slot),
  jewels: () => bag.wearing() ? equipment.jewels() : bag.items().map(i => i.slot).filter(s => s.startsWith("Jewel ")),
  owner: () => app.me.plan ? "of the build" : "you wear",

  // --- questions to Path of Building: each one is asked once, and again after any change of the character ---
  // Until the new answer is here, the page keeps what it said before the change, and says so.
  answers() {
    if (this.memo?.me !== app.me) this.memo = { me: app.me, got: new Map(), said: this.memo?.me.id === app.me.id ? this.memo.said : new Map() };
    return this.memo.got;
  },
  part(key, ask, html, wait = "Calculating") {
    const got = this.answers();
    if (!got.has(key)) {
      got.set(key, null);
      ask().then(v => ({ v }), e => ({ error: e.message })).then(x => { got.set(key, x); if (got === this.answers()) this.draw(true); });
    }
    const x = got.get(key);
    const said = this.memo.said, place = `${key} ${this.item ?? ""}`; // one answer is told differently for all the gear and for one item
    if (!x && said.has(place)) return `<div class="before" aria-busy="true"><p class="updating">Updating</p>${said.get(place)}</div>`;
    if (x && !x.error) said.set(place, html(x.v));
    return !x ? `<p class="loading">${wait}</p>` : x.error ? `<p class="down">${esc(x.error)}</p>` : said.get(place);
  },
  known(key) { return this.answers().get(key)?.v; },
  advice(html, wait) { return this.part("gear", () => read("gear"), html, wait); },
  others(html) { const act = hud.act(); return this.part(`others ${act}`, () => request(`goal-uniques?id=${app.me.id}&act=${act}`), html, "Trying the uniques on this build"); },

  // --- pieces ---
  row: ({ open, pic, name, rarity, note, on, more = "" }) => `<li><button class="gr-row" ${open}${on === undefined ? "" : ` aria-pressed="${on}"`} ${more}><i>${pic}</i><span><b class="${rarity ?? ""}">${name}</b><small>${note}</small></span></button></li>`,
  open: slot => `data-act="gear-open" data-v="${value(slot)}"`,
  button: (name, label, v, on) => act(name, label, v, `gbtn${on ? " on" : ""}`),
  back: label => `<p>${act("gear-back", label, undefined, "gbtn")}</p>`,
  gains: x => [["dps", "damage"], ["ehp", "survival"], ["speed", "movement speed"]].map(([k, label]) => gain(x[k], label)).filter(Boolean).join(" ") || "no gain that Path of Building can measure",

  // --- everything at once ---
  left() {
    if (this.wearing()) return `<h1 class="win-title">${app.me.plan ? "Improve first" : "What to replace first"}</h1><div class="win-body" data-keep="gear left">${this.advice(list => list.length ? `<p class="gr-lead">What a good find brings: the two best prefixes and two best suffixes you can roll at level ${app.me.level}.</p>
      <ul>${list.map(g => this.row({ open: this.open(g.slot), pic: equipment.picture(equipment.find(g.slot)), name: esc(equipment.label(g.slot)), note: `${worn(g)}<br>${effects(g.low, g.high)}${g.sockets?.runes.includes("None") ? "<br>empty socket: a rune is often the easiest gain" : ""}` })).join("")}</ul>`
      : "<p>Nothing here yet. Copy an item in game with Ctrl+C, then press Ctrl+V here.</p>", "Trying better items in every slot")}</div>`;
    const act = hud.act(), g = this.goal();
    if (!goal.follows()) return `<h1 class="win-title">What to aim for</h1><div class="win-body"><p>Aim for a build, and this page shows the gear to have at the end of each act, even before you own anything.</p><p><a class="gbtn gr-link" href="#builds">Choose a build</a></p></div>`;
    const before = this.previous(), news = before && g?.stage.items.filter(i => i.base !== before.find(x => x.slot === i.slot)?.base);
    return `<h1 class="win-title">${act ? `Act ${act}` : "Complete build"}</h1><div class="win-body" data-keep="gear left">${!g ? "<p class=\"loading\">Preparing the gear of this act</p>" : `<p class="gr-lead">What to aim for by level ${g.level}. These are examples, not exact drops: an item with two or three of the modifiers is already good.</p>
      ${news?.length ? `<h2 class="ghead">New in this act</h2><ul>${news.map(i => this.row({ open: this.open(i.slot), pic: equipment.picture(i), name: esc(i.rarity === "UNIQUE" ? itemName(i) : i.base), rarity: i.rarity, note: esc(equipment.label(i.slot)) })).join("")}</ul>` : before ? "<p>The same bases as in the act before, with better modifiers.</p>" : ""}`}</div>`;
  },
  // Gear of the act before, read after the page is shown
  previous() { const acts = hud.acts(), n = acts.indexOf(hud.act()); return n > 0 ? (goal.data.get(acts[n - 1]) ?? aims.acts.get(acts[n - 1]))?.stage.items : null; },
  choice: () => app.me.plan ? "" : `<div class="gr-choice" role="group" aria-label="Which gear">${[["worn", "What I wear"], ["aim", "What to aim for"]].map(([k, label]) => `<button class="gbtn" data-act="gear-mode" data-v="${value(k)}" aria-pressed="${bag.mode === k}">${label}</button>`).join("")}</div>`,
  finds() {
    if (this.wearing() || !this.goal()) return "";
    return `<h2 class="ghead">Uniques worth finding</h2>${this.others(u => {
      const best = Object.entries(u?.uniques ?? {}).flatMap(([slot, list]) => list.map(x => ({ ...x, slot }))).filter(x => Math.max(x.dps, x.ehp, x.speed) >= .005).sort((a, b) => b.score - a.score).slice(0, 6);
      const top = x => { const [k, v] = [["damage", x.dps], ["survival", x.ehp], ["speed", x.speed]].sort((a, b) => b[1] - a[1])[0]; return gain(v, k); };
      return best.length ? `<div class="finds">${best.map(x => `<button data-act="gear-rival" data-v="${value([x.slot, x.name])}" data-unique="${esc(this.key(x.name))}" data-hover aria-label="${esc(x.name)}">${shopArt("unique", x.name)}<b class="UNIQUE">${esc(x.name)}</b>${top(x)}</button>`).join("")}</div>` : "<p>No unique does better than the rares to aim for in this act.</p>";
    })}`;
  },
  key: name => [...bank.uniques?.values() ?? []].find(u => u.name === name)?.key ?? "",
  middle() {
    const wearing = this.wearing(), before = this.previous();
    return `<h1 class="away">Inventory</h1><div class="gr-all ${wearing ? "whole" : ""}" data-keep="gear all">${this.choice()}${equipment.doll(this.items(), this.jewels(), { empty: wearing, fresh: s => !wearing && before && before.find(i => i.slot === s)?.base !== this.at(s)?.base })}${this.finds()}</div>`;
  },
  right() {
    const wearing = this.wearing(), swaps = this.items().filter(i => i.slot.endsWith("Swap")), plan = app.me.plan;
    const tools = [["check", "Check an item", "Paste it or show a screenshot: is it better?"], ["uniques", "All uniques", "Search a name or a modifier"], ["forge", "Make a rare", "Choose its modifiers, see what it brings"], ["vendor", "Vendor search", "A text that lights up what you want"], ["filter", "Loot filter", "Shows what the build wants on the ground"]]
      .filter(([k]) => !plan || !hud.act() || k === "vendor" || k === "filter");
    return `<h2 class="win-title">Found something?</h2><div class="win-body" data-keep="gear right"><ul class="gr-tools">${tools.map(([k, name, note]) => `<li><button class="gr-tool" data-act="gear-tool" data-v="${value(k)}"><b>${name}</b><small>${note}</small></button></li>`).join("")}</ul>
      ${plan && hud.act() ? `<p class="gr-lead">The gear of an act comes from the complete build.</p>${this.button("hud-act", "Change it in the complete build", 0)}` : ""}
      ${wearing || this.goal() ? `<h2 class="ghead">Second weapon set</h2>${swaps.length ? `<p>The game swaps by itself when you use a skill tied to this set.</p><ul>${swaps.map(i => this.row({ open: this.open(i.slot), pic: equipment.picture(i), name: esc(i.rarity === "UNIQUE" || wearing ? itemName(i) : i.base), rarity: i.rarity, note: esc(equipment.label(i.slot).split(",")[0]) })).join("")}</ul>` : `<p>${wearing ? "Nothing in it." : "This build leaves it free."} <a href="#gems">Skills outside the build</a> can use it.</p>`}` : ""}</div>`;
  },

  // --- one item is open: the inventory gets small on the left ---
  shelf() {
    const wearing = this.wearing();
    return `<h2 class="win-title">Inventory</h2><div class="win-body gr-shelf" data-keep="gear shelf">${this.choice()}${equipment.doll(this.items(), this.jewels(), { small: true, empty: wearing, chosen: this.item })}
      <button class="gr-switch" role="switch" aria-checked="${equipment.tiers}" data-act="gear-tiers"><span><b>Ranges and best tiers</b><small>As the game shows them with Alt held. T1 is the best tier.</small></span><i></i></button></div>`;
  },
  tree: slot => /^Jewel \d/.test(slot) ? act("goal-socket", "Show the socket on the tree", +slot.slice(6), "gbtn") : "",
  trade: i => i?.trade ? `<a class="gbtn gr-link" href="${esc(i.trade)}" target="_blank" rel="noopener">Search the trade site</a>` : "",

  aimed() {
    const i = this.at(this.item), plan = app.me.plan;
    return `${this.back("All gear")}<p class="gr-over">${esc(equipment.label(this.item))} to aim for</p>${equipment.card(i, { big: true, aim: true })}
      <div class="gr-do">${plan ? this.button("hud-act", "Change it in the complete build", 0) : act("gear-tool", "I found one: check it", "check", "gbtn on")}${this.trade(i)}${this.tree(this.item)}</div>`;
  },
  rivals(u) {
    const slot = this.item, mine = !app.me.plan && equipment.find(slot), old = this.previous()?.find(i => i.slot === slot), rare = u?.rares[slot], list = [];
    if (mine) list.push({ key: "mine", name: "You wear", it: mine, note: esc(itemName(mine)) });
    for (const x of u?.uniques[slot] ?? []) list.push({ key: x.name, name: esc(x.name), it: equipment.unique(x), pic: shopArt("unique", x.name), note: this.gains(x), say: [x.fresh && "New this league.", x.source && `${x.source}.`, x.uncounted.length && "The lines marked “not counted” may bring more."].filter(Boolean).join(" ") });
    if (rare?.lines.length) list.push({ key: "rare", name: "A rare instead", it: { base: rare.base, rarity: "RARE", mods: rare.lines.map(line => ({ line: ranged(line) })), plain: true }, pic: shopArt("base", rare.base), note: this.gains(rare) });
    if (old) list.push({ key: "old", name: "The act before", it: old, note: esc(old.rarity === "UNIQUE" ? itemName(old) : old.base) });
    return list;
  },
  compared() {
    const wait = !/^(Flask|Charm|Jewel)|Swap$/.test(this.item), draw = u => {
      const list = this.rivals(u), on = list.find(x => x.key === this.rival) ?? list[0];
      return on ? `<ul>${list.map(x => this.row({ open: `data-act="gear-rival" data-v="${value([this.item, x.key])}"`, pic: x.pic ?? equipment.picture(x.it), name: x.name, rarity: x.it.rarity, note: x.note, on: x === on })).join("")}</ul>
        <div class="gr-beside">${equipment.card(on.it, { pic: "", aim: on.key === "old", note: on.say ? `<p class="card-needs">${esc(on.say)}</p>` : "" })}</div>` : "<p>Nothing to compare it with.</p>";
    };
    return `<h2 class="win-title">Compare with</h2><div class="win-body" data-keep="gear beside">${wait ? this.others(draw) : draw(null)}</div>`;
  },

  worn() {
    const slot = this.item, i = equipment.find(slot), over = i?.mods.some(m => m.above);
    const name = `<p class="gr-over">${esc(equipment.label(slot))} ${this.owner()}</p>`;
    if (this.edit && i) return `${this.back("Cancel")}${name}${values.html(i)}`;
    return `${this.back("All gear")}${name}${i ? equipment.card(i, { big: true }) : "<p>Nothing here yet.</p>"}${over ? "<p class=\"down\">A modifier is higher than this slot can roll in Path of Building's current data. Expect a bit less than shown.</p>" : ""}
      <div class="gr-do">${act("gear-tool", i ? "Check another item" : "Add an item", "check", "gbtn on")}${i?.sockets ? this.button("gear-beside", "Runes and sockets", "runes") : ""}${i?.mods.length || i?.quality != null ? this.button("gear-edit", "Correct the values", true) : ""}
        ${this.button("gear-tool", "Make a rare", "forge")}${i ? this.button("take-off", app.me.plan ? "Take it out" : "Take it off") : ""}${this.trade(i)}${this.tree(slot)}</div>`;
  },
  // What is beside a worn item: the modifiers to look for, the uniques, the runes, and the item of the build
  tabs() {
    const i = equipment.find(this.item), aim = !app.me.plan && this.goal()?.stage.items.find(x => x.slot === this.item);
    return [!/^(Flask|Charm)/.test(this.item) && !this.item.endsWith("Swap") && ["look", "Look for"], ["uniques", "Uniques"], i?.sockets && ["runes", "Runes"], aim && ["aim", "Aim for"]].filter(Boolean);
  },
  around() {
    const tabs = this.tabs(), on = tabs.find(([k]) => k === this.beside)?.[0] ?? tabs[0][0];
    const show = { look: () => this.look(), uniques: () => this.uniques(), runes: () => sockets.html(), aim: () => { const x = this.goal().stage.items.find(y => y.slot === this.item); return `${equipment.card(x, { aim: true })}<div class="gr-do">${this.trade(x)}</div>`; } };
    return `<div class="gr-tabs" role="group" aria-label="Beside it">${tabs.map(([k, label]) => `<button class="gbtn" data-act="gear-beside" data-v="${value(k)}" aria-pressed="${k === on}">${label}</button>`).join("")}</div><div class="win-body" data-keep="gear ${on}">${show[on]()}</div>`;
  },
  look() {
    return this.advice(list => {
      const g = list.find(x => x.slot === this.item);
      if (!g?.look.length) return "<p>Path of Building finds no modifier to compare here. See the uniques, or make a rare.</p>";
      const tier = t => `<i class="tier ${t.tier === 1 ? "best" : ""}">T${t.tier}</i><span class="MAGIC">${t.lines.map(l => esc(ranged(l))).join("<br>")}</span>`, says = t => t.level > app.me.level ? `<small>from item level ${t.level}</small>` : effects(t.low, t.high);
      return `${g.rarity === "UNIQUE" ? `<p>A unique always has the same modifiers. ${g.perfect ? `The best rolls this one can have would bring ${this.gains(g.perfect)}.` : "Its ranges are unknown here: copy it in game with Ctrl+Alt+C to add them."} To go further, look for a rare with:</p>` : "<p class=\"gr-lead\">What to look for in this slot, most useful first. Open a line to see its other tiers.</p>"}
        <ul class="look">${g.look.map(m => { const best = m.tiers[m.best - 1], rest = m.tiers.filter(t => t !== best); return `<li>${rest.length ? `<details><summary>${tier(best)}${says(best)}</summary>${rest.map(t => `<p>${tier(t)}${says(t)}</p>`).join("")}</details>` : `<p>${tier(best)}${says(best)}</p>`}</li>`; }).join("")}</ul>
        ${g.mark ? `<p>If you reforge it, mark <span class="MAGIC">${esc(g.mark.line)}</span>. It brings you the least.</p>` : ""}`;
    }, "Trying better modifiers on it");
  },

  // --- uniques: those of a slot, tried on the character, or all of them ---
  fits(x) { return (!this.wearable || x.level <= app.me.level) && this.words.toLowerCase().split(/\s+/).every(w => `${x.name} ${x.base ?? ""} ${x.type} ${x.lines.join(" ")}`.toLowerCase().includes(w)); },
  filters: label => `<input type="search" id="gear-words" placeholder="${label}" aria-label="${label}" value="${esc(bag.words)}" autocomplete="off"><label class="gr-tick"><input type="checkbox" id="gear-wearable"${bag.wearable ? " checked" : ""}> Only what level ${app.me.level} can wear</label>`,
  list(all, row) {
    const some = all.slice(0, this.SHOWN + this.more), left = all.length - some.length;
    return some.map(row).join("") + (left ? `<li>${act("gear-more", `Show more, ${left} left`, undefined, "gbtn")}</li>` : "") || `<li>Nothing matches.${this.wearable ? " Untick the level to see more." : ""}</li>`;
  },
  uniqueRow(x, note) { return this.row({ open: `data-act="gear-try" data-v="${value(x.key)}"`, more: `data-unique="${esc(x.key)}" data-hover`, pic: shopArt("unique", x.name), name: esc(x.name), rarity: "UNIQUE", note }); },
  uniqueRows() {
    if (this.tool === "uniques") return this.list([...bank.uniques.values()].filter(x => this.fits(x)), x => this.uniqueRow(x, `${esc(x.base)}${x.level > 1 ? `, level ${x.level}` : ""}`));
    const here = equipment.find(this.item);
    return this.list((this.known(`uniques ${this.item}`) ?? []).map(g => ({ ...bank.uniques.get(g.key), ...g })).filter(x => x.name && this.fits(x)), x => this.uniqueRow(x, [here?.rarity === "UNIQUE" && itemName(here) === x.name ? app.me.plan ? "the build has it" : "you wear it"
      : x.cancels ? "not measured: it cancels something your build relies on" : this.gains(x), x.lacks && "<span class=\"down\">attributes too low</span>"].filter(Boolean).join("<br>")));
  },
  uniques() {
    if (!bank.uniques) return "<p class=\"loading\">Reading every unique</p>";
    const slot = this.item;
    return this.part(`uniques ${slot}`, () => send("uniques", { slot }), () => `<p class="gr-lead">Every unique for this slot with average rolls, most useful first. Choose one to try it on.</p>${this.filters("Name or modifier")}<ul id="gear-list">${this.uniqueRows()}</ul>`, "Trying every unique on you");
  },

  // --- the page ---
  TOOLS: {
    check: () => [items.form(), items.answer()],
    uniques: () => [`<h1 class="win-title">All uniques</h1><p class="win-sub">Every unique Path of Building knows. Choose one to try it on.</p><div class="gr-find">${bag.filters("Name or modifier")}</div><ul class="gr-grid" id="gear-list">${bank.uniques ? bag.uniqueRows() : "<li class=\"loading\">Reading every unique</li>"}</ul>`, `<h2 class="win-title">For one slot</h2><div class="win-body"><p>Open a slot of your inventory, then “Uniques”: Path of Building tries each one on you, and the best comes first.</p></div>`],
    forge: () => forge.page(),
    vendor: () => loot.vendor(),
    filter: () => loot.filter(),
  },
  // soft: an answer came in the background, so what the player is typing stays
  draw(soft) {
    if (app.view !== "gear" || !$("gear-mid")) return;
    if (this.item && !this.wearing() && this.goal() && !this.at(this.item)) this.item = null;
    if (this.item && !this.wearing() && !this.goal()) return this.write("<p class=\"loading\">Preparing the gear of this act</p>", "");
    if (this.tool) { const [middle, right] = this.TOOLS[this.tool](); return this.write(this.back(this.tool === "forge" && forge.base ? "All bases" : this.before ? "Back" : this.item ? equipment.label(this.item) : "All gear") + middle, right, soft); }
    if (this.item) return this.wearing() ? this.write(this.worn(), this.around(), soft) : this.write(this.aimed(), this.compared());
    panels.write($("gear-left"), this.left());
    panels.write($("gear-mid"), this.middle());
    panels.write($("gear-right"), this.right());
  },
  write(middle, right, soft) {
    panels.write($("gear-left"), this.shelf());
    if (!soft || !this.edit) panels.write($("gear-mid"), `<div class="gr-open" data-keep="gear ${this.tool ?? this.item}">${middle}</div>`);
    panels.write($("gear-right"), right);
  },
  // Opens something else: the search starts again, and a small window goes back to the top
  go(change) { details.hide(true); this.words = ""; this.more = 0; this.edit = false; Object.assign(this, change); this.draw(); if (innerWidth <= 1150) $("gear-mid").scrollIntoView({ block: "start" }); },

  async load() {
    aims.open();
    if (this.who !== app.me.id) { this.who = app.me.id; Object.assign(this, { mode: this.asked ? this.mode : stage().items.length || !goal.follows() ? "worn" : "aim", item: this.asked ? this.item : null, tool: null, before: null, edit: false }); forge.base = null; }
    this.asked = false;
    this.draw();
    bank.load().then(() => this.draw(true), e => say(e.message, true));
    if (!goal.follows()) return;
    const key = aims.key;
    try {
      await goal.load(); this.draw(true);
      const acts = hud.acts(), before = acts[acts.indexOf(hud.act()) - 1];
      if (before === undefined || goal.data.has(before) || aims.acts.has(before)) return;
      const found = await request(`goal?id=${app.me.id}&act=${before}`);
      if (key === aims.key) { aims.acts.set(before, found); this.draw(true); }
    } catch (e) { say(e.message, true); }
  },
};
const worn = g => g.empty ? `Empty, try a ${esc(g.base)}` : `<span class="${g.rarity}">${esc(itemName(g))}</span>`;

views.gear = {
  html: () => `<section class="win gr-left" id="gear-left" aria-label="Gear"></section><section class="win middle gr-mid" id="gear-mid"></section><section class="win gr-right" id="gear-right" aria-label="Beside it"></section>`,
  show: () => bag.load(),
  start() {
    const root = $("main"), list = () => { const box = $("gear-list"); if (box) box.innerHTML = bag.tool === "forge" ? forge.baseRows() : bag.uniqueRows(); };
    root.addEventListener("input", e => {
      if (e.target.id === "gear-words") { bag.words = e.target.value; bag.more = 0; list(); }
      if (e.target.id === "item-text") items.text = e.target.value;
      if (e.target.id === "rune-words") { bag.words = e.target.value; $("rune-list").innerHTML = sockets.rows(); }
      if (e.target.id === "forge-words") { bag.words = e.target.value; forge.offers(); }
    });
    root.addEventListener("change", e => {
      if (e.target.id === "gear-wearable") { bag.wearable = e.target.checked; list(); }
      if (e.target.id === "forge-slot") { bag.item = e.target.value || null; bag.draw(); }
      if (e.target.id === "forge-level") forge.setLevel(Math.round(+e.target.value));
    });
    root.addEventListener("paste", e => { if (e.target.id === "item-text") setTimeout(() => items.check($("item-text").value)); });
  },
};
// An item copied in game can be pasted anywhere on the page
document.addEventListener("paste", e => {
  const text = e.clipboardData?.getData("text") ?? "";
  if (app.view !== "gear" || !app.me || e.target.closest?.("input, textarea") || !/^(Item Class|Rarity):/m.test(text)) return;
  e.preventDefault();
  if (bag.tool !== "check") bag.go({ tool: "check", before: null });
  items.check(text);
});

actions["gear-mode"] = mode => bag.go({ mode, tool: null, before: null });
actions["gear-open"] = (slot, button) => motion.change(() => bag.go({ item: slot, tool: null, before: null, rival: null }),
  bag.item === null ? button.querySelector("img:not(.sign)") : null, () => document.querySelector(".item-card.big .card-art img"));
actions["gear-set"] = n => {
  equipment.set = n;
  if (bag.item?.startsWith("Weapon")) { const slot = equipment.slotName(bag.item.replace(" Swap", "")); if (bag.wearing() || bag.at(slot)) bag.item = slot; }
  bag.draw();
};
// From a tool to the item, from the item to all the gear
actions["gear-back"] = () => {
  if (bag.edit) return bag.go({});
  if (bag.tool === "forge" && forge.base) { forge.base = null; items.clear(); return bag.go({}); }
  if (bag.tool) { items.clear(); return bag.go({ tool: bag.before, before: null }); }
  const slot = bag.item;
  return motion.change(() => bag.go({ item: null }), document.querySelector(".item-card.big .card-art img"), () => document.querySelector(`.slot[data-slot="${slot}"] > img`));
};
actions["gear-tool"] = tool => { items.clear(); bag.go({ tool, before: null }); };
actions["gear-beside"] = beside => bag.go({ beside });
actions["gear-rival"] = ([slot, rival]) => bag.go({ item: slot, rival });
actions["gear-tiers"] = () => { equipment.tiers = !equipment.tiers; bag.draw(); };
actions["gear-edit"] = edit => { bag.go({}); bag.edit = edit; bag.draw(); $("values").querySelector("input")?.focus(); };
actions["gear-more"] = () => { bag.more += 96; $("gear-list").innerHTML = bag.tool === "forge" ? forge.baseRows() : bag.uniqueRows(); };
actions["gear-try"] = async key => {
  bag.go({ before: bag.tool, tool: "check" }); items.busy = true; bag.draw();
  try { await items.check((await request("unique", { name: key })).text); } catch (e) { items.busy = false; say(e.message, true); actions["gear-back"](); }
};
actions["take-off"] = () => change("equip", { slot: bag.item }, `${equipment.label(bag.item)} is empty`);
