// A rare made by hand: its base, its item level and its modifiers, with what each one would bring.
const forge = {
  base: null, mods: [], kept: null, level: 1, answer: null, turn: 0,
  KINDS: { "Weapon 1": ["Bow", "Crossbow", "Claw", "Dagger", "Spear", "Flail", "Wand", "Sceptre", "Staff", "Talisman", "One Hand Axe", "One Hand Mace",
    "One Hand Sword", "Two Hand Axe", "Two Hand Mace", "Two Hand Sword", "Fishing Rod"],
    "Weapon 2": ["Shield", "Focus", "Quiver", "Claw", "Dagger", "Wand", "One Hand Axe", "One Hand Mace", "One Hand Sword"] },
  kinds: slot => forge.KINDS[slot.replace(" Swap", "")] ?? [slot.replace(/ \d+$/, "")],
  slots: () => [...Object.keys(equipment.AREA), ...equipment.jewels()],

  facts: b => [b.weapon?.min && `${b.weapon.min} to ${b.weapon.max} physical damage, ${b.weapon.speed} attacks per second`,
    ...Object.entries(b.defence ?? {}).filter(([, v]) => typeof v === "number" && v).map(([k, v]) => k === "MovementPenalty" ? `${Math.round(v * 100)}% movement speed penalty` : `${v} ${k.replace(/([a-z])([A-Z])/g, "$1 $2")}`), ...b.lines.map(ranged)].filter(Boolean),

  page() {
    return !bank.bases ? ["<p class=\"loading\">Reading every base of the game</p>", ""] : this.base ? this.bench() : this.shop();
  },
  // --- the base ---
  shop() {
    const slots = this.slots();
    if (bag.item && !slots.includes(bag.item)) slots.push(bag.item);
    return [`<h1 class="win-title">Make a rare</h1><p class="win-sub">Pick a base. You choose its modifiers next.</p><div class="gr-find"><select id="forge-slot" aria-label="Slot">${options([["", "Any slot"], ...slots.map(s => [s, equipment.label(s)])], bag.item ?? "")}</select>${bag.filters("Name of a base")}</div><ul class="gr-grid" id="gear-list">${this.baseRows()}</ul>`,
      `<h2 class="win-title">What it is for</h2><div class="win-body"><p>See what a rare could bring before you craft it or look for it: Path of Building measures each modifier on you.</p></div>`];
  },
  baseRows() {
    const kinds = bag.item ? this.kinds(bag.item) : this.slots().flatMap(s => this.kinds(s)).concat("Jewel").filter(k => k !== "Flask" && k !== "Charm");
    return bag.list([...bank.bases.values()].filter(b => kinds.includes(b.type) && bag.fits(b)).sort((a, b) => b.level - a.level), b => bag.row({ open: `data-act="forge-base" data-v="${value(b.name)}"`, pic: shopArt("base", b.name), name: esc(b.name), note: [esc(b.type) + (b.level > 1 ? `, level ${b.level}` : ""), ...this.facts(b).slice(0, 2).map(esc)].join("<br>") }));
  },

  // --- the modifiers ---
  tierOf(s) { return s.tiers.findIndex(t => this.mods.includes(t.id)); },
  lines: t => t.lines.map(l => esc(ranged(l))).join("<br>"),
  bench() {
    const a = this.answer;
    if (!a) return [`<p class="loading">Reading the modifiers of ${esc(this.base)}</p>`, ""];
    const chosen = a.series.filter(s => this.tierOf(s) >= 0), count = kind => chosen.filter(s => s.kind === kind).length;
    const mine = kind => [...chosen.filter(s => s.kind === kind).map(s => {
      const t = this.tierOf(s), tier = s.tiers[t], name = esc(s.label.join(" and "));
      const nudge = (to, sign, word) => `<button class="gbtn" data-act="forge-swap" data-v="${value([tier.id, to?.id])}" aria-label="${word} tier of ${name}"${to && to.level <= this.level ? "" : " disabled"}>${sign}</button>`;
      return `<li><i class="tier ${t ? "" : "best"}">T${t + 1}</i><span class="MAGIC">${this.lines(tier)}</span><span class="gr-nudge">${nudge(s.tiers[t + 1], "−", "Lower")}${nudge(s.tiers[t - 1], "+", "Higher")}<button class="gbtn" data-act="forge-drop" data-v="${value(tier.id)}" aria-label="Remove ${name}">×</button></span></li>`;
    }), ...Array.from({ length: Math.max(0, a.limit - count(kind)) }, () => `<li class="free">Free ${kind.toLowerCase()}</li>`)].join("");
    return [`<h1 class="away">Make a rare</h1>${equipment.card({ ...a.found.item, name: this.base, plain: true, mods: [] }, { big: true, pic: shopArt("base", this.base) })}
      <label class="gr-level">Item level <input type="number" id="forge-level" min="1" max="100" value="${this.level}"></label>
      <div class="made"><div><h2 class="ghead">Prefixes</h2><ul>${mine("Prefix")}</ul></div><div><h2 class="ghead">Suffixes</h2><ul>${mine("Suffix")}</ul></div></div>${this.mods.length ? items.slots(a.found) : ""}`,
      `<h2 class="win-title">Modifiers to add</h2><div class="gr-find"><input type="search" id="forge-words" placeholder="Find a modifier" aria-label="Find a modifier" value="${esc(bag.words)}" autocomplete="off"><p class="gr-lead">The best tier that item level ${this.level} allows, most useful first. Average rolls.</p></div><div class="win-body" id="forge-offers" data-keep="forge">${this.offered()}</div>`];
  },
  offered() {
    const a = this.answer, chosen = a.series.filter(s => this.tierOf(s) >= 0), used = new Set(chosen.map(s => s.group)), words = bag.words.toLowerCase();
    return [["Prefix", "Prefixes"], ["Suffix", "Suffixes"]].map(([kind, title]) => {
      const full = chosen.filter(s => s.kind === kind).length >= a.limit, list = a.series.filter(s => s.kind === kind && s.best && !used.has(s.group) && s.label.join(" ").toLowerCase().includes(words));
      return `<h3 class="ghead">${title}</h3><ul class="look">${list.map(s => { const t = s.tiers[s.best - 1]; return `<li><button data-act="forge-add" data-v="${value(t.id)}"${full ? " disabled" : ""}><i class="tier ${s.best === 1 ? "best" : ""}">T${s.best}</i><span class="MAGIC">${this.lines(t)}</span><span class="effect">${gain(s.dps, "damage")} ${gain(s.ehp, "survival")}</span></button></li>`; }).join("") || "<li>None matches.</li>"}</ul>`;
    }).join("");
  },
  offers() { $("forge-offers").innerHTML = this.offered(); },

  async craft() {
    const turn = ++this.turn, base = this.base, type = bank.bases.get(base).type, fits = s => this.kinds(s).includes(type);
    const slot = bag.item && fits(bag.item) ? bag.item : this.slots().find(fits) ?? "";
    $("gear-right").setAttribute("aria-busy", "true");
    try {
      const answer = await send("forge", { slot, base, mods: this.mods, level: this.level });
      if (turn !== this.turn || this.base !== base) return;
      this.answer = answer; this.kept = [...this.mods];
      items.text = answer.text; items.found = answer.found;
    } catch (e) {
      if (turn !== this.turn) return;
      say(e.message, true);
      if (this.kept) this.mods = [...this.kept]; else this.base = null;
    } finally { if (turn === this.turn) $("gear-right")?.removeAttribute("aria-busy"); }
    bag.draw();
  },
  setLevel(n) {
    if (!this.answer || !(n >= 1 && n <= 100)) return bag.draw();
    const needs = new Map(this.answer.series.flatMap(s => s.tiers.map(t => [t.id, t.level])));
    this.level = n; this.mods = this.mods.filter(m => needs.get(m) <= n); // drops the modifiers this level no longer allows
    return this.craft();
  },
};
actions["forge-base"] = name => {
  Object.assign(forge, { base: name, mods: [], kept: null, answer: null, level: Math.min(100, Math.max(app.me.level, bank.bases.get(name).level, 1)) });
  bag.go({});
  return forge.craft();
};
actions["forge-add"] = id => { forge.mods = [...forge.mods, id]; return forge.craft(); };
actions["forge-drop"] = id => { forge.mods = forge.mods.filter(m => m !== id); return forge.craft(); };
actions["forge-swap"] = ([from, to]) => { forge.mods = forge.mods.map(m => m === from ? to : m); return forge.craft(); };
