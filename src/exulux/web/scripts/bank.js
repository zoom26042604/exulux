// Item bank of the Gear page: every unique and base, sorted by what they bring, and the forge where a rare is made by hand.
const ranged = line => line.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, "($1 to $2)");
const finder = {
  slot: null, mode: "goal", words: "", wearable: true, more: 0, SHOWN: 48, gains: null, turn: 0, view: "list",
  forge: null, // { base, mods: [id], level, words, answer }
  KINDS: { "Weapon 1": ["Bow", "Crossbow", "Claw", "Dagger", "Spear", "Flail", "Wand", "Sceptre", "Staff", "Talisman", "One Hand Axe", "One Hand Mace",
    "One Hand Sword", "Two Hand Axe", "Two Hand Mace", "Two Hand Sword", "Fishing Rod"],
    "Weapon 2": ["Shield", "Focus", "Quiver", "Claw", "Dagger", "Wand", "One Hand Axe", "One Hand Mace", "One Hand Sword"] },
  kinds: slot => finder.KINDS[slot] ?? [slot.replace(/ \d+$/, "")],

  art: (kind, name) => `<img src="/art/${kind}/${encodeURIComponent(name)}" alt="" loading="lazy" data-gone>`,
  card(key) {
    const u = bank.uniques?.get(key);
    return u ? `<div class="text-card"><h3 class="UNIQUE">${esc(u.name)}</h3><p class="sub">${esc(u.base)}${u.level ? `, level ${u.level}` : ""}</p><ul>${u.lines.map(l => `<li>${esc(ranged(l))}</li>`).join("")}</ul></div>` : "";
  },
  facts: b => [b.weapon?.min && `${b.weapon.min} to ${b.weapon.max} physical damage, ${b.weapon.speed} attacks per second`,
    ...Object.entries(b.defence ?? {}).filter(([, v]) => typeof v === "number" && v).map(([k, v]) => `${v} ${k.replace(/([a-z])([A-Z])/g, "$1 $2")}`),
    ...b.lines.map(ranged)].filter(Boolean),
  baseCard(name) {
    const b = bank.bases?.get(name), needs = b && [["str", "Strength"], ["dex", "Dexterity"], ["int", "Intelligence"]].filter(([k]) => b[k]).map(([k, n]) => `${b[k]} ${n}`);
    return b ? `<div class="text-card"><h3>${esc(b.name)}</h3><p class="sub">${esc([b.type, b.level && `level ${b.level}`, ...needs].filter(Boolean).join(", "))}</p><ul>${this.facts(b).map(l => `<li>${esc(l)}</li>`).join("")}</ul></div>` : "";
  },

  html: () => `<section id="finder" class="finder"><div class="bag"><h2 id="finder-title">My gear</h2><div class="gear" id="finder-slots"></div><div id="finder-jewels"></div><p id="finder-all"></p></div>
    <div id="finder-panel"></div></section>`,

  // The bag shows the gear to aim for while we look at it, and what the character wears otherwise
  aiming: () => finder.mode === "goal" && finder.view === "list" && goal.data.has(goal.act),
  shown: slot => finder.aiming() ? goal.item(slot) : equipment.find(slot),

  slots() {
    $("finder-title").textContent = this.aiming() ? goal.act ? `Goal, act ${goal.act}` : "Goal" : "My gear";
    $("finder-slots").innerHTML = equipment.SLOTS.map(([area, slot, sign]) => {
      const it = this.shown(slot), symbol = sign ? `<img class="sign" src="${ASSETS}/slots/${sign}.png" alt="">` : "";
      return `<button class="slot ${it ? it.rarity : "empty"} ${area}" style="grid-area:${area}" data-act="find-slot" data-v="${value(slot)}" aria-pressed="${this.slot === slot}" aria-label="${esc(`${slot}: ${it ? itemName(it) : "empty"}`)}">${
        it?.art ? `<img src="${ASSETS}/items/${esc(it.art)}" alt="">` : symbol}</button>`;
    }).join("");
    $("finder-jewels").innerHTML = equipment.jewelRow(s => {
      const it = this.shown(s);
      return `<button class="slot ${it ? it.rarity : "empty"}" data-act="find-slot" data-v="${value(s)}" aria-pressed="${this.slot === s}" aria-label="${esc(`${equipment.label(s)}: ${it ? itemName(it) : "empty"}`)}">${
        it?.art ? `<img src="${ASSETS}/items/${esc(it.art)}" alt="">` : ""}</button>`;
    });
    $("finder-all").innerHTML = this.slot ? `<span class="row">${equipment.find(this.slot) ? act("find-details", "Runes and values", undefined, "link") : ""}${act("find-slot", "Show every slot", null, "link")}</span>` : "<small>Choose a slot to see what helps it most.</small>";
  },

  head() {
    const place = this.slot ? ` for ${equipment.label(this.slot).toLowerCase()}` : "";
    return `<div class="finder-head"><div class="modes" role="group" aria-label="What to look for">${[["goal", "Gear to aim for"], ["look", "Upgrade what I wear"], ["uniques", "Uniques"], ["bases", "Make a rare"], ["paste", "Paste or screenshot"]].map(([id, label]) =>
      `<button data-act="find-mode" data-v="${value(id)}" aria-pressed="${this.mode === id}">${label}</button>`).join("")}</div>
      ${this.mode === "paste" || this.mode === "goal" ? "" : this.mode === "look" ? `<p class="wide">${this.slot ? "" : "Slots where a good find helps you most, first. "}A good find has the two best prefixes and two best suffixes you can roll at level ${app.me.level}, on the base you wear.</p><p class="hint wide">A modifier rolls inside the range in brackets, so each gain goes from its lowest roll to its highest. T1 is the best tier. Open a modifier to see its other tiers.</p>` : `<p class="row"><input type="search" id="find-words" placeholder="${this.mode === "uniques" ? "Name or modifier" : "Name of a base"}" aria-label="Find an item" value="${esc(this.words)}" autocomplete="off">
        <label class="tick"><input type="checkbox" id="find-wearable"${this.wearable ? " checked" : ""}> Only what level ${app.me.level} can wear</label></p>
        <p class="hint">${this.mode === "uniques" ? this.slot ? `Every unique${place}, with average rolls. The most useful to you first.` : "Every unique Path of Building knows." : `Pick a base${place}. You choose its modifiers next.`}</p>`}</div>`;
  },

  panel() {
    const box = $("finder-panel");
    if (!box) return;
    if (this.view === "item") box.innerHTML = `<p>${act("find-back", "Back to the list", undefined, "link")}</p><div id="item-result" aria-live="polite">${items.result() || "<p class=\"loading\">Calculating</p>"}</div>`;
    else if (this.view === "forge") this.showForge();
    else if (this.mode === "goal") { this.slots(); goal.showGear(box); }
    else if (this.mode === "look") this.look(box);
    else if (this.mode === "paste") box.innerHTML = `${this.head()}${items.form()}<div id="item-result" aria-live="polite">${items.result()}</div>`;
    else { box.innerHTML = `${this.head()}<ul class="finds" id="find-list"></ul><p id="find-more"></p>`; this.list(); }
  },

  look(box) {
    box.innerHTML = `${this.head()}<div id="slots"><p class="loading">Calculating every slot</p></div>`;
    return fill("slots", "gear", list => {
      const mine = this.slot ? list.filter(g => g.slot === this.slot) : list;
      return mine.length ? `<ul class="slot-list">${mine.map(slotRow).join("")}</ul>` : this.slot ? `<p>Nothing to compare here yet. See the uniques for this slot, or make a rare.</p>` : "<p>Your character wears nothing yet. Paste an item from the game and choose “Wear it”.</p>";
    });
  },

  found() {
    const words = this.words.toLowerCase().split(/\s+/).filter(Boolean), kinds = this.slot && this.kinds(this.slot);
    const text = x => `${x.name} ${x.base ?? ""} ${x.type} ${x.lines.join(" ")}`.toLowerCase();
    const fits = x => (!this.wearable || x.level <= app.me.level) && words.every(w => text(x).includes(w));
    if (this.mode === "bases") return [...bank.bases.values()].filter(b => (kinds ? kinds.includes(b.type) : wornKinds.has(b.type)) && fits(b)).map(x => ({ x }));
    if (!this.slot) return [...bank.uniques.values()].filter(fits).map(x => ({ x }));
    return (this.gains ?? []).map(g => ({ ...g, x: bank.uniques.get(g.key) })).filter(g => g.x && fits(g.x));
  },

  list() {
    const box = $("find-list");
    if (!box) return;
    const all = this.found(), shown = this.SHOWN + this.more, unique = this.mode === "uniques", worn = this.slot && equipment.find(this.slot);
    box.innerHTML = all.slice(0, shown).map(({ x, dps, ehp, lacks, cancels }) => {
      const here = unique && worn?.rarity === "UNIQUE" && worn.name.split(", ")[0] === x.name, id = unique ? x.key : x.name;
      const note = here ? "<small>you wear it</small>"
        : unique && this.slot ? `${gain(dps, "damage")}${gain(ehp, "survival")}${!gain(dps, "") && !gain(ehp, "") ? `<small>${cancels ? "not measured: it cancels something your build relies on" : "not measured"}</small>` : ""}${lacks ? "<small class=\"down\">attributes too low</small>" : ""}`
        : `<small>${x.level > 1 ? `level ${x.level}` : esc(x.type)}</small>`;
      return `<li><button data-act="${unique ? "find-unique" : "find-base"}" data-v="${value(id)}" data-${unique ? "unique" : "base"}="${esc(id)}" data-hover>
        <i class="pic">${this.art(unique ? "unique" : "base", x.name)}</i><b class="${unique ? "UNIQUE" : ""}">${esc(x.name)}</b>${note}</button></li>`;
    }).join("") || (unique && this.slot && !this.gains ? "<li class=\"none loading\">Trying every unique on you</li>" : `<li class="none">Nothing matches.${this.wearable ? " Untick the level to see more." : ""}</li>`);
    $("find-more").innerHTML = all.length > shown ? act("find-more", `Show more (${all.length - shown} left)`, undefined, "link") : "";
  },

  async rank() {
    this.gains = null; this.panel();
    if (!this.slot || this.mode !== "uniques" || this.view !== "list") return;
    const turn = ++this.turn;
    try {
      const gains = await send("uniques", { slot: this.slot });
      if (turn === this.turn) { this.gains = gains; this.list(); }
    } catch (e) { say(e.message, true); }
  },

  // --- forge ---
  async craft() {
    const f = this.forge, turn = ++this.turn, b = bank.bases.get(f.base);
    $("forge")?.setAttribute("aria-busy", "true");
    const fits = s => this.kinds(s).includes(b.type);
    const slot = this.slot && fits(this.slot) ? this.slot : [...equipment.SLOTS.map(s => s[1]), ...equipment.jewels()].find(fits) ?? "";
    try {
      const answer = await send("forge", { slot, base: f.base, mods: f.mods, level: f.level });
      if (turn !== this.turn || this.forge !== f) return;
      f.answer = answer; f.kept = [...f.mods];
      items.text = answer.text; items.found = answer.found;
      this.showForge();
    } catch (e) {
      if (this.forge !== f) return;
      say(e.message, true);
      if (f.kept) { f.mods = [...f.kept]; this.showForge(); } else { this.view = "list"; this.panel(); }
    }
  },

  showForge() {
    const f = this.forge, box = $("finder-panel"), a = f.answer;
    if (!box) return;
    const back = act("find-back", "Back to the bases", undefined, "link");
    if (!a) { box.innerHTML = `<p>${back}</p><p class="loading">Reading the modifiers of ${esc(f.base)}</p>`; return; }
    const focus = document.activeElement?.id, at = document.activeElement?.selectionStart, scroll = [...document.querySelectorAll(".mod-list")].map(x => x.scrollTop);
    const tierOf = s => s.tiers.findIndex(t => f.mods.includes(t.id)), chosen = a.series.filter(s => tierOf(s) >= 0);
    const used = new Set(chosen.map(s => s.group)), words = f.words.toLowerCase(), count = kind => chosen.filter(s => s.kind === kind).length;
    const lines = t => t.lines.map(l => esc(ranged(l))).join("<br>");
    const mine = kind => [...chosen.filter(s => s.kind === kind).map(s => {
      const t = tierOf(s), tier = s.tiers[t], up = s.tiers[t - 1], down = s.tiers[t + 1], name = esc(s.label.join(" and "));
      const nudge = (to, sign, word) => `<button class="nudge" data-act="forge-swap" data-v="${value([tier.id, to?.id])}" aria-label="${word} tier of ${name}"${to && to.level <= f.level ? "" : " disabled"}>${sign}</button>`;
      return `<li><span class="tier t${t + 1}">T${t + 1}</span><span class="mod">${lines(tier)}</span>
        <span class="row">${nudge(down, "−", "Lower")}${nudge(up, "+", "Higher")}${act("forge-drop", "Remove", tier.id, "link")}</span></li>`;
    }), ...Array.from({ length: a.limit - count(kind) }, () => `<li class="open">Open ${kind.toLowerCase()}</li>`)].join("");
    const offer = kind => a.series.filter(s => s.kind === kind && s.best && !used.has(s.group) && s.label.join(" ").toLowerCase().includes(words)).map(s => {
      const tier = s.tiers[s.best - 1];
      return `<li><button data-act="forge-add" data-v="${value(tier.id)}"${count(kind) >= a.limit ? " disabled" : ""}><span class="tier t${s.best}">T${s.best}</span><span class="mod">${lines(tier)}</span>
        <span class="effect">${gain(s.dps, "damage")}${gain(s.ehp, "survival")}</span></button></li>`;
    }).join("");
    box.innerHTML = `<div id="forge" class="forge"><p class="row">${back}<label>Item level <input type="number" id="forge-level" min="1" max="100" value="${f.level}"></label></p>
      <div class="forge-top"><div class="card"><div class="forge-art">${this.art("base", f.base)}</div>${equipment.sheet({ ...a.found.item, name: f.base, plain: true })}</div>
        <div class="made-list"><h3>Prefixes</h3><ul>${mine("Prefix")}</ul><h3>Suffixes</h3><ul>${mine("Suffix")}</ul></div></div>
      ${f.mods.length ? a.found.slots.length ? `<ul class="slots">${a.found.slots.map(s => items.slot(s)).join("")}</ul>` : "<p>This does not fit any slot of your character. Weapons also depend on what your other hand holds.</p>" : ""}
      <p class="row"><input type="search" id="forge-words" placeholder="Find a modifier" aria-label="Find a modifier" value="${esc(f.words)}" autocomplete="off"><small>The best tier item level ${f.level} allows, most useful first. Values are average rolls.</small></p>
      <div class="mod-lists">${[["Prefix", "Prefixes to add"], ["Suffix", "Suffixes to add"]].map(([k, t]) => `<div><h3>${t}</h3><ul class="mod-list">${offer(k) || "<li>None matches.</li>"}</ul></div>`).join("")}</div></div>`;
    if (focus && $(focus)) { $(focus).focus({ preventScroll: true }); if (focus === "forge-words") $(focus).setSelectionRange(at, at); }
    document.querySelectorAll(".mod-list").forEach((x, i) => { x.scrollTop = scroll[i] ?? 0; });
  },
};
const wornKinds = new Set(["Jewel", ...equipment.SLOTS.flatMap(([, s]) => finder.kinds(s))].filter(k => k !== "Flask" && k !== "Charm"));

const look = change => { change(); finder.more = 0; details.hide(true); return finder.rank(); };
const top = () => $("finder").scrollIntoView({ block: "start" });
actions["find-slot"] = slot => look(() => { finder.slot = slot; finder.view = "list"; finder.slots(); });
actions["find-mode"] = mode => look(() => { finder.mode = mode; finder.view = "list"; finder.words = ""; finder.slots(); });
actions["find-details"] = () => { equipment.choose(finder.slot); $("equipment").scrollIntoView({ block: "start" }); };
actions["find-more"] = () => { finder.more += 96; finder.list(); };
actions["find-back"] = () => look(() => { finder.view = "list"; finder.forge = null; items.text = ""; items.found = null; });
actions["find-unique"] = async key => {
  details.hide(true);
  items.found = null; finder.view = "item"; finder.panel(); top();
  try {
    const { text } = await request("unique", { name: key });
    await items.check(text);
  } catch (e) { say(e.message, true); finder.view = "list"; finder.panel(); }
};
actions["find-base"] = name => {
  details.hide(true);
  finder.forge = { base: name, mods: [], level: Math.min(100, Math.max(app.me.level, bank.bases.get(name).level, 1)), words: "" };
  finder.view = "forge"; finder.panel(); top();
  return finder.craft();
};
actions["forge-add"] = id => { finder.forge.mods.push(id); return finder.craft(); };
actions["forge-drop"] = id => { finder.forge.mods = finder.forge.mods.filter(m => m !== id); return finder.craft(); };
actions["forge-swap"] = ([from, to]) => { finder.forge.mods = finder.forge.mods.map(m => m === from ? to : m); return finder.craft(); };

views.gear = {
  html: () => wearing.html() + finder.html(),
  async show() {
    wearing.show(); finder.slots();
    try { await bank.load(); } catch (e) { return say(e.message, true); }
    if (!$("finder")) return;
    finder.view === "list" ? finder.rank() : finder.panel();
  },
  start() {
    wearing.start();
    const root = $("finder");
    root.addEventListener("input", e => {
      if (e.target.id === "find-words") { finder.words = e.target.value; finder.more = 0; finder.list(); }
      if (e.target.id === "forge-words") { finder.forge.words = e.target.value; finder.showForge(); }
    });
    root.addEventListener("change", e => {
      if (e.target.id === "find-wearable") { finder.wearable = e.target.checked; finder.list(); }
      if (e.target.id === "forge-level") {
        const f = finder.forge, n = Math.round(+e.target.value);
        if (!f.answer || !(n >= 1 && n <= 100)) return finder.showForge();
        const needs = new Map(f.answer.series.flatMap(s => s.tiers.map(t => [t.id, t.level])));
        f.level = n; f.mods = f.mods.filter(m => needs.get(m) <= n); // drops the modifiers this level no longer allows
        finder.craft();
      }
    });
    root.addEventListener("paste", e => { if (e.target.id === "item-text") setTimeout(() => items.check($("item-text").value)); });
  },
};
