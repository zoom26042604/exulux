// Équipement : inventaire du jeu, fiche de l'objet choisi avec ses tiers, et caractéristiques.
const equipment = {
  SLOTS: [["w1", "Weapon 1", "weapon"], ["w2", "Weapon 2", "shield"], ["he", "Helmet", "helmet"], ["bo", "Body Armour", "body_armour"],
    ["gl", "Gloves", "gloves"], ["ft", "Boots", "boots"], ["am", "Amulet", "amulet"], ["be", "Belt", "belt"], ["r1", "Ring 1", "ring_left"],
    ["r2", "Ring 2", "ring_right"], ["f1", "Flask 1", "flask"], ["f2", "Flask 2", "flask"], ["c1", "Charm 1"], ["c2", "Charm 2"], ["c3", "Charm 3"]],
  set: 1, // jeu d'armes affiché
  chosen: "Body Armour",

  html: () => `<section id="equipment">${numbers.head()}<div class="sheet"><div class="bag"><div class="sets" id="sets"></div><div class="gear" id="gear"></div>
      <p class="hint" id="gear-note"></p></div><div class="card" id="item" aria-live="polite"></div><div class="figures" id="figures"></div></div>
    <div class="priorities">${Object.entries(B.gearPriorities ?? {}).map(([k, v]) => `<div><h3>${esc(k)}, most important first</h3><ol>${v.map(x => `<li>${rich(x)}</li>`).join("")}</ol></div>`).join("")}
    ${B.vendorSearch ? `<div><h3>Vendor search</h3><p>Paste this in a vendor's search box to highlight useful items.</p><code>${esc(B.vendorSearch)}</code><button class="button" id="copy">Copy search</button></div>` : ""}</div></section>`,

  hasPanel: () => $("item").offsetParent !== null,
  find: (name, from = stage()) => from?.items.find(i => i.slot === name),
  slotName: name => equipment.set === 2 && name.startsWith("Weapon") ? `${name} Swap` : name,

  slot([area, base, sign]) {
    const name = this.slotName(base), it = this.find(name), p = previous();
    const symbol = sign ? `<img class="sign" src="${ASSETS}/slots/${sign}.png" alt="">` : "";
    if (!it) return `<div class="slot empty ${area}" style="grid-area:${area}" role="img" aria-label="${esc(base)}: empty">${symbol}</div>`;
    const fresh = p && itemKey(it) !== itemKey(this.find(name, p));
    return `<button class="slot ${it.rarity} ${area}" style="grid-area:${area}" data-slot="${esc(name)}" aria-label="${esc(`${base}: ${itemName(it)}${fresh ? ", new at this stage" : ""}`)}">
      ${it.art ? `<img src="${ASSETS}/items/${esc(it.art)}" alt="">` : symbol}${fresh ? "<small>new</small>" : ""}</button>`;
  },

  // "+(41-45)% to Fire Resistance" -> "41 to 45%"
  rolls: text => [...text.matchAll(/\(([\d.]+)-([\d.]+)\)(%?)/g)].map(m => `${m[1]} to ${m[2]}${m[3]}`).join(", ") || text.match(/[\d.]+%?/)?.[0] || "",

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
    if (it.rarity === "NORMAL") return it.mods.length ? `<ul class="plain">${it.mods.map(m => `<li>${esc(m.line)}</li>`).join("")}</ul>` : "";
    if (it.rarity === "UNIQUE") return it.mods.length ? `<ul class="plain unique-mods">${it.mods.map(m => {
      const notes = [m.rolls?.filter(r => r.min !== undefined && r.min !== r.max).map(r => `${r.min} to ${r.max}`).join(", "), m.ignored && "not counted by Path of Building"].filter(Boolean);
      return `<li>${esc(m.line)}${notes.length ? `<small>${esc(notes.join(", "))}</small>` : ""}</li>`;
    }).join("")}</ul>` : "";
    const all = it.mods.map(m => this.mod(m));
    return [["Prefix", "Prefixes"], ["Suffix", "Suffixes"], ["Other", "No tier found in Path of Building"]].map(([kind, title]) => {
      const some = all.filter(m => m.kind === kind);
      return some.length ? `<div class="mods"><h4>${title}</h4><ul>${some.map(m => m.html).join("")}</ul></div>` : "";
    }).join("");
  },

  card(slot) {
    const it = this.find(slot), old = this.find(slot, previous());
    if (!it) return "";
    const replaced = old && itemName(old) !== itemName(it);
    return this.sheet(it, replaced ? `<p class="before">Replaces ${esc(itemName(old))} from ${esc(previous().label)}.</p>` : "");
  },

  sheet(it, after = "") {
    const frame = ["left", "middle", "right"].map(s => `--${s}:url(${ASSETS}/slots/${it.rarity}-${s}.png)`).join(";");
    return `<h3 class="card-title ${it.rarity}" style="${frame}">${esc(itemName(it))}${it.base && itemName(it) !== it.base ? `<span>${esc(it.base)}</span>` : ""}</h3>
      <div class="card-body">${it.level ? `<p class="req">Requires level ${it.level}</p>` : ""}
      ${it.missing ? "<p>Path of Building does not have this item yet, so its modifiers are unknown here.</p>" : ""}
      ${it.implicits.length ? `<ul class="plain">${it.implicits.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}${this.mods(it)}${after}</div>`;
  },

  choose(slot) {
    if (!this.find(slot)) slot = (this.find("Weapon 1") ?? stage().items[0])?.slot;
    $("item").innerHTML = slot ? this.card(slot) : "";
    document.querySelectorAll("#gear [data-slot]").forEach(b => b.setAttribute("aria-pressed", b.dataset.slot === slot));
    if (slot) this.chosen = slot;
  },

  show() {
    const swap = stage().items.some(i => i.slot.endsWith("Swap"));
    if (!swap) this.set = 1;
    $("sets").innerHTML = swap ? [1, 2].map(n => `<button data-set="${n}" aria-pressed="${this.set === n}">Weapon set ${n}</button>`).join("") : "";
    $("gear").innerHTML = this.SLOTS.map(x => this.slot(x)).join("");
    const over = stage().items.flatMap(i => i.mods).filter(m => m.above).length;
    $("gear-note").classList.toggle("warn", over > 0);
    $("gear-note").textContent = over ? `${over} ${over > 1 ? "modifiers are" : "modifier is"} higher than the slot can roll in Path of Building's current data, marked “over”. Expect a bit less damage and defence than shown.`
      : "T1 is the best tier. How many tiers exist depends on the slot.";
    this.choose(this.chosen);
  },

  start() {
    const gear = $("gear"), pick = e => {
      const b = e.target.closest("[data-slot]");
      if (b && this.hasPanel() && b.dataset.slot !== this.chosen) this.choose(b.dataset.slot);
    };
    gear.addEventListener("pointerover", e => { if (e.pointerType === "mouse") pick(e); });
    gear.addEventListener("focusin", pick);
    gear.addEventListener("click", pick);
    $("sets").addEventListener("click", e => {
      const n = +e.target.dataset.set;
      if (!n) return;
      this.set = n; this.chosen = this.slotName("Weapon 1");
      this.show();
      $("sets").querySelector(`[data-set="${n}"]`).focus();
    });
    $("copy")?.addEventListener("click", async e => {
      try { await navigator.clipboard.writeText(B.vendorSearch); e.target.textContent = "Copied"; }
      catch { getSelection().selectAllChildren(document.querySelector(".priorities code")); e.target.textContent = "Selected, press Ctrl+C"; }
    });
  },
};
