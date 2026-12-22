// Gear: the game's inventory, details of the chosen item with its tiers, and attributes.
const equipment = {
  SLOTS: [["w1", "Weapon 1", "weapon"], ["w2", "Weapon 2", "shield"], ["he", "Helmet", "helmet"], ["bo", "Body Armour", "body_armour"],
    ["gl", "Gloves", "gloves"], ["ft", "Boots", "boots"], ["am", "Amulet", "amulet"], ["be", "Belt", "belt"], ["r1", "Ring 1", "ring_left"],
    ["r2", "Ring 2", "ring_right"], ["f1", "Flask 1", "flask"], ["f2", "Flask 2", "flask"], ["c1", "Charm 1"], ["c2", "Charm 2"], ["c3", "Charm 3"]],
  set: 1, // weapon set on display
  chosen: "Body Armour",

  html: () => `<section id="equipment">${numbers.head()}<div class="sheet"><div class="bag"><div class="sets" id="sets"></div><div class="gear" id="gear"></div>
      <div id="jewels"></div><p class="hint" id="gear-note"></p></div><div class="card" id="item" aria-live="polite"></div><div class="figures" id="figures"></div></div><div id="all-stats"></div></section>`,

  hasPanel: () => $("item").offsetParent !== null,
  find: name => stage().items.find(i => i.slot === name),
  slotName: name => equipment.set === 2 && name.startsWith("Weapon") ? `${name} Swap` : name,

  // Jewel sockets taken on the tree. PoB names their slot after the passive: "Jewel 15484"
  jewels: () => [...state.alloc.keys()].filter(id => T.nodes[id]?.[2] === "Socket").sort((a, b) => a - b).map(id => `Jewel ${id}`),
  label: slot => { const n = equipment.jewels().indexOf(slot); return n >= 0 ? `Jewel ${n + 1}` : equipment.near(slot) ? `Jewel socket near ${equipment.near(slot)}` : slot; },
  // The closest notable or keystone, to find a jewel socket on the tree the way players name it
  near(slot) {
    const n = slot.startsWith("Jewel ") && T.nodes[slot.slice(6)];
    if (!n) return null;
    let best = null, far = Infinity;
    for (const m of Object.values(T.nodes)) {
      if (m[5] || (m[2] !== "Notable" && m[2] !== "Keystone")) continue;
      const d = (m[0] - n[0]) ** 2 + (m[1] - n[1]) ** 2;
      if (d < far) { far = d; best = m[3]; }
    }
    return best;
  },
  jewelRow(html) {
    const all = this.jewels();
    return all.length ? `<h3>Jewels</h3><div class="jewels">${all.map(html).join("")}</div>` : "";
  },

  slot([area, base, sign]) {
    const name = this.slotName(base), it = this.find(name);
    const symbol = sign ? `<img class="sign" src="${ASSETS}/slots/${sign}.png" alt="">` : "";
    if (!it) return `<div class="slot empty ${area}" style="grid-area:${area}" role="img" aria-label="${esc(base)}: empty">${symbol}</div>`;
    const free = it.sockets?.runes.includes("None");
    return `<button class="slot ${it.rarity} ${area}" style="grid-area:${area}" data-slot="${esc(name)}" aria-label="${esc(`${base}: ${itemName(it)}${free ? ", empty socket" : ""}`)}">
      ${it.art ? `<img src="${ASSETS}/items/${esc(it.art)}" alt="">` : symbol}${free ? "<small>empty socket</small>" : ""}</button>`;
  },

  // "+(41-45)% to Fire Resistance" -> "41 to 45%"
  rolls: text => [...text.matchAll(/\(([\d.]+)-([\d.]+)\)(%?)/g)].map(m => `${m[1]} to ${m[2]}${m[3]}`).join(", ") || text.match(/[\d.]+%?/)?.[0] || "",

  // The game's Alt view: "Adds 2(2-3) to 5(4-6) Cold Damage", each number followed by its range
  ranged(m) {
    const ranges = [...(m.affixes?.[0]?.range ?? "").matchAll(/\(([\d.]+)-([\d.]+)\)/g)];
    let n = 0;
    const nums = m.line.match(/\d[\d.]*/g) ?? [];
    if (m.affixes?.length !== 1 || !ranges.length || ranges.length !== nums.length) return esc(m.line);
    return m.line.split(/(\d[\d.]*)/).map((part, k) => k % 2 ? `${esc(part)}<small>(${ranges[n][1]}-${ranges[n++][2]})</small>` : esc(part)).join("");
  },
  // "{ Prefix Modifier "Frosted" (Tier: 10) — Damage, Elemental, Cold, Attack }", as in game
  heading(a) {
    const tags = (a.tags ?? []).filter(t => !t.includes("_") && t !== "resource").map(t => t[0].toUpperCase() + t.slice(1));
    return `${a.kind} Modifier${a.affix ? ` “${esc(a.affix)}”` : ""} (Tier: ${a.tier})${tags.length ? ` — ${tags.join(", ")}` : ""}`;
  },
  altMod(m) {
    if (!m.affixes || m.above) return `<li><p class="mod-line">${esc(m.line)}</p>${m.above ? `<small class="warn">Higher than this slot can roll: T1 is only ${esc(this.rolls(m.above.range))}</small>` : "<small>No tier found in Path of Building</small>"}</li>`;
    const best = m.affixes.filter(a => a.tier > 1).map(a => `T1 is ${esc(this.rolls(a.best))}, item level ${a.bestLevel}`);
    return `<li>${m.affixes.map(a => `<p class="mod-head">${this.heading(a)}</p>`).join("")}<p class="mod-line">${this.ranged(m)}</p>${
      best.length ? `<small>${best.join("<br>")}</small>` : ""}</li>`;
  },

  mod(m) {
    if (m.above) return { kind: m.above.kind, html: `<li><span class="tier over">over</span><span class="text">${esc(m.line)}</span>
      <small>T1 on this slot is only ${esc(this.rolls(m.above.range))}</small></li>` };
    if (!m.affixes) return { kind: "Other", html: `<li><span class="tier"></span><span class="text">${esc(m.line)}</span></li>` };
    const label = m.affixes.map(a => `T${a.tier}`).join("+"), worst = Math.max(...m.affixes.map(a => a.tier));
    const notes = m.affixes.map(a => `${[a.range.includes("(") && esc(this.rolls(a.range)), a.of > 1 && `tier ${a.tier} of ${a.of}`, `item level ${a.level}`].filter(Boolean).join(", ")}${a.hybrid ? ", shared with another line" : ""}${a.desecrated ? ", desecrated" : ""}${
      a.tier > 1 ? `<br>T1 is ${esc(this.rolls(a.best))}, item level ${a.bestLevel}` : ""}`);
    return { kind: m.affixes[0].kind, html: `<li><span class="tier t${worst}">${label}</span><span class="text">${esc(m.line)}</span><small>${notes.join("<br>plus ")}</small></li>` };
  },

  mods(it) {
    if (it.rarity === "NORMAL" || it.plain) return it.mods.length ? `<ul class="plain">${it.mods.map(m => `<li>${esc(m.line)}</li>`).join("")}</ul>` : "";
    if (it.rarity === "UNIQUE") return it.mods.length ? `<ul class="plain unique-mods">${it.mods.map(m => {
      const notes = [m.rolls?.filter(r => r.min !== undefined && r.min !== r.max).map(r => `${r.min} to ${r.max}`).join(", "), m.ignored && "not counted by Path of Building"].filter(Boolean);
      return `<li>${esc(m.line)}${notes.length ? `<small>${esc(notes.join(", "))}</small>` : ""}</li>`;
    }).join("")}</ul>` : "";
    const kind = m => m.above?.kind ?? m.affixes?.[0]?.kind ?? "Other";
    const order = ["Prefix", "Suffix", "Other"], sorted = [...it.mods].sort((a, b) => order.indexOf(kind(a)) - order.indexOf(kind(b)));
    return `<ul class="alt-mods">${sorted.map(m => this.altMod(m)).join("")}</ul>`;
  },

  card(slot) {
    const it = this.find(slot);
    return it ? this.sheet(it) : "";
  },

  sockets: it => !it.sockets?.count ? "" : `<ul class="sockets" aria-label="Sockets">${it.sockets.runes.map(n => n === "None" ? "<li><i></i><span>Empty socket</span></li>"
    : `<li><i>${it.sockets.art?.[n] ? `<img src="${ASSETS}/items/${esc(it.sockets.art[n])}" alt="">` : ""}</i><span>${esc(n)}</span></li>`).join("")}</ul>`,

  // Armour, Evasion and Energy Shield, as on the item in game. With range, the total from the lowest to the highest rolls.
  defences: (it, range) => !it.defences ? "" : `<p class="defences">${[["Armour", "Armour"], ["Evasion", "Evasion Rating"], ["EnergyShield", "Energy Shield"]]
    .filter(([k]) => it.defences[k]).map(([k, label]) => {
      const d = it.defences[k], spread = range && d.low != null && d.high != null && Math.round(d.low) !== Math.round(d.high);
      return `<span>${label}: <b>${spread ? `${fmt(d.low)} to ${fmt(d.high)}` : fmt(d.value)}</b>${range && d.base && (spread || Math.round(d.base) !== Math.round(d.value)) ? ` <small>(${fmt(d.base)} on the base)</small>` : ""}</span>`;
    }).join("")}</p>`,

  // Lines of a weapon's tooltip. As in game, a value its modifiers changed is blue
  weapon: it => {
    const w = it.weapon;
    if (!w) return "";
    const line = (label, v, up, cls = "") => `<span>${label}: <b class="${up ? "MAGIC" : ""}${cls}">${v}</b></span>`;
    return `${w.damage.map(d => line(`${d.kind} Damage`, `${Math.round(d.min)}-${Math.round(d.max)}`, d.kind === "Physical" && d.up, d.kind === "Physical" ? "" : ` ${d.kind.toLowerCase()}`)).join("")}
      ${line("Critical Hit Chance", `${w.crit.toFixed(2)}%`, w.critUp)}${line("Attacks per Second", w.aps.toFixed(2), w.apsUp)}
      ${w.dps ? `<span class="soft">Damage per second of the weapon: <b>${fmt(w.dps)}</b></span>` : ""}`;
  },

  // "Requires: Level 5, 14 Str", as in game
  requires(it) {
    const parts = [it.level > 1 && `Level <b>${it.level}</b>`, ...[["str", "Str"], ["dex", "Dex"], ["int", "Int"]].filter(([k]) => it.needs?.[k] > 0).map(([k, n]) => `<b>${it.needs[k]}</b> ${n}`)].filter(Boolean);
    return parts.length ? `<p class="req">Requires: ${parts.join(", ")}</p>` : "";
  },

  // Laid out as the game's tooltip with Alt held: class, numbers, requirements, item level, then each modifier and its tier
  sheet(it) {
    const frame = ["left", "middle", "right"].map(s => `--${s}:url(${ASSETS}/slots/${it.rarity}-${s}.png)`).join(";");
    const numbers = `${it.class ? `<span class="class">${esc(it.class)}</span>` : ""}${it.quality ? `<span>Quality: <b class="MAGIC">+${it.quality}%</b></span>` : ""}${this.weapon(it)}${this.defences(it)}`;
    return `<h3 class="card-title ${it.rarity}" style="${frame}">${esc(itemName(it))}${it.base && itemName(it) !== it.base ? `<span>${esc(it.base)}</span>` : ""}</h3>
      <div class="card-body">${numbers ? `<div class="numbers">${numbers}</div>` : ""}${this.requires(it)}${it.itemLevel ? `<p class="req">Item Level: <b>${it.itemLevel}</b></p>` : ""}
      ${it.missing ? "<p>Path of Building does not have this item yet, so its modifiers are unknown here.</p>" : ""}${this.sockets(it)}
      ${it.implicits.length ? `<ul class="plain">${it.implicits.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}${this.mods(it)}</div>`;
  },

  choose(slot) {
    if (!this.find(slot)) slot = (this.find("Weapon 1") ?? stage().items[0])?.slot;
    $("item").innerHTML = slot ? this.card(slot) : "";
    document.querySelectorAll(".bag [data-slot]").forEach(b => b.setAttribute("aria-pressed", b.dataset.slot === slot));
    if (slot) this.chosen = slot;
  },

  show() {
    const swap = stage().items.some(i => i.slot.endsWith("Swap"));
    if (!swap) this.set = 1;
    $("sets").innerHTML = swap ? [1, 2].map(n => `<button data-set="${n}" aria-pressed="${this.set === n}">Weapon set ${n}</button>`).join("") : "";
    $("gear").innerHTML = this.SLOTS.map(x => this.slot(x)).join("");
    $("jewels").innerHTML = this.jewelRow(s => {
      const it = this.find(s), name = this.label(s);
      return it ? `<button class="slot ${it.rarity}" data-slot="${s}" aria-label="${esc(`${name}: ${itemName(it)}`)}">${it.art ? `<img src="${ASSETS}/items/${esc(it.art)}" alt="">` : ""}</button>`
        : `<div class="slot empty" role="img" aria-label="${name}: empty"></div>`;
    });
    const over = stage().items.flatMap(i => i.mods).filter(m => m.above).length;
    $("gear-note").classList.toggle("warn", over > 0);
    $("gear-note").textContent = over ? `${over} ${over > 1 ? "modifiers are" : "modifier is"} higher than the slot can roll in Path of Building's current data, marked “over”. Expect a bit less damage and defence than shown.`
      : "T1 is the best tier. How many tiers exist depends on the slot.";
    this.choose(this.chosen);
  },

  start() {
    const gear = $("gear").parentElement, pick = e => {
      const b = e.target.closest("[data-slot]");
      if (b && this.hasPanel() && b.dataset.slot !== this.chosen) this.choose(b.dataset.slot);
    };
    // Only a real movement counts: a page can open under a mouse that stays still
    gear.addEventListener("pointermove", e => { if (e.pointerType === "mouse" && (e.movementX || e.movementY)) pick(e); });
    gear.addEventListener("focusin", pick);
    gear.addEventListener("click", pick);
    $("sets").addEventListener("click", e => {
      const n = +e.target.dataset.set;
      if (!n) return;
      this.set = n; this.chosen = this.slotName("Weapon 1");
      this.show();
      $("sets").querySelector(`[data-set="${n}"]`).focus();
    });
  },
};
