// The items of a character or of a build: the inventory laid out as in game, and the card of one item.
const ranged = line => line.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, "($1 to $2)");
const shopArt = (kind, name) => `<img src="/art/${kind}/${encodeURIComponent(name)}" alt="" loading="lazy" data-gone>`;

const equipment = {
  // Places in the game's own window, measured on 637 x 478, and the picture of an empty slot
  AREA: { "Weapon 1": [58, 22, 107, 212, "weapon"], "Weapon 2": [471, 22, 107, 212, "shield"], Helmet: [264, 8, 107, 107, "helmet"], Amulet: [393, 114, 55, 55, "amulet"], "Ring 1": [186, 180, 55, 55, "ring_left"],
    "Body Armour": [264, 126, 107, 160, "body_armour"], "Ring 2": [393, 180, 55, 55, "ring_right"], Gloves: [135, 245, 107, 107, "gloves"], Belt: [264, 298, 107, 54, "belt"], Boots: [393, 245, 107, 107, "boots"],
    "Flask 1": [160, 363, 55, 106, "flask"], "Charm 1": [239, 390, 53, 53], "Charm 2": [292, 390, 53, 53], "Charm 3": [345, 390, 53, 53], "Flask 2": [420, 363, 55, 106, "flask"] },
  BESIDE: 8, // jewels that fit on both sides of the flasks
  set: 1, // weapon set in hand

  find: slot => stage().items.find(i => i.slot === slot),
  slotName: slot => equipment.set === 2 && /^Weapon \d$/.test(slot) ? `${slot} Swap` : slot,

  // Jewel sockets taken on the tree. PoB names their slot after the passive: "Jewel 15484"
  jewels: () => [...state.alloc.keys()].filter(id => T.nodes[id]?.[2] === "Socket").sort((a, b) => a - b).map(id => `Jewel ${id}`),
  label(slot) {
    if (slot.startsWith("Jewel ")) return equipment.near(slot) ? `Jewel near ${equipment.near(slot)}` : "Jewel";
    return slot.replace(/^Weapon 1/, "Main hand").replace(/^Weapon 2/, "Off hand").replace(" Swap", ", weapon set II");
  },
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

  // --- the inventory. empty: an empty slot opens too. chosen: the slot that is open, in the small version ---
  picture: i => i?.art ? `<img src="${ASSETS}/items/${esc(i.art)}" alt="">` : "",
  holes: i => i.sockets?.count ? `<i class="holes" aria-hidden="true">${i.sockets.runes.map(n => `<i class="${n === "None" ? "" : "on"}"></i>`).join("")}</i>` : "",
  place: ([x, y, w, h]) => `left:${x / 6.37}%;top:${y / 4.78}%;width:${w / 6.37}%;height:${h / 4.78}%`,
  cell(slot, i, box, { empty, chosen, fresh }) {
    const style = box ? ` style="${this.place(box)}"` : "", sign = box?.[4] ? `<img class="sign" src="${ASSETS}/slots/${box[4]}.png" alt="">` : "", name = this.label(slot);
    if (!i && !empty) return `<div class="slot"${style} role="img" aria-label="${esc(name)}: empty">${sign}</div>`;
    const free = i?.sockets?.runes.includes("None");
    return `<button class="slot ${i ? `rarity-${i.rarity}` : ""} ${i && fresh?.(slot) ? "fresh" : ""}"${style} data-act="gear-open" data-v="${value(slot)}" ${i ? `data-slot="${esc(slot)}"` : ""} data-hover aria-pressed="${chosen === slot}"
      aria-label="${esc(`${name}: ${i ? itemName(i) : "empty"}${free ? ", empty socket" : ""}`)}">${i ? this.picture(i) || `<span class="nopic">${esc(i.base || itemName(i))}</span>` : sign}${i ? this.holes(i) : ""}</button>`;
  },
  doll(items, jewels, how = {}) {
    const at = s => items.find(i => i.slot === s), other = this.set === 2 ? 1 : 2, swaps = items.some(i => i.slot.endsWith("Swap"));
    const spare = (n, box) => { const i = at(`Weapon ${n}${other === 2 ? " Swap" : ""}`);
      return `<button class="slot spare" style="${this.place(box)}" data-act="gear-set" data-v="${other}" aria-label="Take weapon set ${other} in hand${i ? `: ${esc(itemName(i))}` : ""}">${this.picture(i)}</button>`; };
    const sets = x => `<div class="sets" style="left:${x / 6.37}%" role="group" aria-label="Weapon set">${[1, 2].map(n => `<button data-act="gear-set" data-v="${n}" aria-pressed="${this.set === n}" aria-label="Weapon set ${n}">${"I".repeat(n)}</button>`).join("")}</div>`;
    const beside = jewels.slice(0, this.BESIDE), more = jewels.slice(this.BESIDE);
    return `<div class="doll ${how.small ? "small" : ""}">${swaps || how.empty ? sets(58) + sets(471) : ""}${swaps ? spare(1, [3, 22, 49, 106]) + spare(2, [584, 22, 49, 106]) : ""}
      ${Object.entries(this.AREA).map(([s, box]) => { const slot = this.slotName(s); return this.cell(slot, at(slot), box, how); }).join("")}
      ${beside.map((s, n) => this.cell(s, at(s), [(n % 4 < 2 ? 14 : 516) + n % 2 * 54, 363 + (n > 3 ? 54 : 0), 52, 52], how)).join("")}</div>
      ${more.length ? `<div class="more-jewels">${more.map(s => this.cell(s, at(s), null, how)).join("")}</div>` : ""}`;
  },

  // --- one item ---
  tiers: false, // the ranges and best tiers, as the game shows them with Alt held
  // "+(41-45)% to Fire Resistance" -> "41 to 45%"
  rolls: text => [...text.matchAll(/\(([\d.]+)-([\d.]+)\)(%?)/g)].map(m => `${m[1]} to ${m[2]}${m[3]}`).join(", ") || text.match(/[\d.]+%?/)?.[0] || "",
  // "Adds 2(2-3) to 5(4-6) Cold Damage": each number followed by its range
  spread(m) {
    const ranges = [...(m.affixes?.[0]?.range ?? "").matchAll(/\(([\d.]+)-([\d.]+)\)/g)], nums = m.line.match(/\d[\d.]*/g) ?? [];
    let n = 0;
    if (m.affixes?.length !== 1 || !ranges.length || ranges.length !== nums.length) return esc(m.line);
    return m.line.split(/(\d[\d.]*)/).map((part, k) => k % 2 ? `${esc(part)}<span class="range">(${ranges[n][1]}-${ranges[n++][2]})</span>` : esc(part)).join("");
  },
  heading(a) {
    const tags = (a.tags ?? []).filter(t => !t.includes("_") && t !== "resource");
    return `${a.kind}${a.affix ? ` “${esc(a.affix)}”` : ""}, tier ${a.tier}${a.of > 1 ? ` of ${a.of}` : ""}, item level ${a.level}${a.hybrid ? ", shared with another line" : ""}${a.desecrated ? ", desecrated" : ""}${tags.length ? `. ${tags.map(esc).join(", ")}` : ""}`;
  },
  // aim: an item to look for shows the range of the tier, not the roll of an example
  mod(m, it, aim) {
    const text = esc(aim ? goal.range(m) : m.line), note = (t, cls = "") => `<small class="${cls}">${t}</small>`;
    if (it.rarity === "UNIQUE") {
      const rolls = m.rolls?.filter(r => r.min !== undefined && r.min !== r.max).map(r => `${r.min} to ${r.max}`).join(", ");
      return `<li>${text}${rolls ? note(rolls) : ""}${m.ignored ? note("not counted by Path of Building") : ""}</li>`;
    }
    if (it.rarity === "NORMAL" || it.plain) return `<li>${text}</li>`;
    if (m.above) return `<li><i class="tier">over</i>${text}${note(`Higher than this slot can roll: T1 is only ${esc(this.rolls(m.above.range))}`, "down")}</li>`;
    if (!m.affixes) return `<li><i class="tier"></i>${text}${this.tiers ? note("No tier found in Path of Building") : ""}</li>`;
    const tier = `<i class="tier ${m.affixes.some(a => a.tier === 1) ? "best" : ""}">${m.affixes.map(a => `T${a.tier}`).join("+")}</i>`;
    if (!this.tiers) return `<li>${tier}${text}</li>`;
    return `<li>${tier}${aim ? text : this.spread(m)}${m.affixes.map(a => note(this.heading(a))).join("")}${m.affixes.filter(a => a.tier > 1).map(a => note(`T1 is ${esc(this.rolls(a.best))}, item level ${a.bestLevel}`)).join("")}</li>`;
  },
  mods(it, aim) {
    const order = ["Prefix", "Suffix"], rank = m => { const n = order.indexOf(m.above?.kind ?? m.affixes?.[0]?.kind); return n < 0 ? 2 : n; };
    const list = it.rarity === "UNIQUE" ? it.mods : [...it.mods].sort((a, b) => rank(a) - rank(b));
    return list.length ? `<ul class="mods ${it.rarity === "UNIQUE" || it.rarity === "NORMAL" || it.plain ? "flat" : ""}">${list.map(m => this.mod(m, it, aim)).join("")}</ul>` : "";
  },
  // The numbers at the top of an item. As in game, a value its modifiers changed is blue
  numbers(it, aim) {
    const one = (label, v, cls = "") => `<div><dt>${label}</dt><dd class="${cls}">${v}</dd></div>`, w = it.weapon, d = it.defences ?? {};
    const defence = ([k, label]) => {
      const x = d[k], spread = (aim || this.tiers) && x.low != null && x.high != null && Math.round(x.low) !== Math.round(x.high);
      return one(label, `${aim && spread ? `${fmt(x.low)} to ${fmt(x.high)}` : fmt(x.value)}${!aim && spread ? ` <small>${fmt(x.low)} to ${fmt(x.high)}</small>` : ""}`, x.base && Math.round(x.base) !== Math.round(x.value) ? "MAGIC" : "");
    };
    return (w ? (w.dps ? one("Damage per second", fmt(w.dps)) : "") + w.damage.map(x => one(`${x.kind} damage`, `${Math.round(x.min)} to ${Math.round(x.max)}`, x.kind === "Physical" ? x.up ? "MAGIC" : "" : x.kind.toLowerCase())).join("")
      + one("Critical hits", `${w.crit.toFixed(2)}%`, w.critUp ? "MAGIC" : "") + one("Attacks per second", w.aps.toFixed(2), w.apsUp ? "MAGIC" : "") : "")
      + [["Armour", "Armour"], ["Evasion", "Evasion"], ["EnergyShield", "Energy Shield"]].filter(([k]) => d[k]).map(defence).join("") + (it.quality ? one("Quality", `+${it.quality}%`, "MAGIC") : "");
  },
  runes(it) {
    const s = it.sockets;
    if (!s?.count) return "";
    const full = s.runes.filter(n => n !== "None"), free = s.count - full.length;
    return `<p class="card-runes">${this.holes(it)}${[...new Set(full)].map(n => `<span>${s.art?.[n] ? `<img src="${ASSETS}/items/${esc(s.art[n])}" alt="">` : ""}${esc(n)}${full.filter(x => x === n).length > 1 ? ` ×${full.filter(x => x === n).length}` : ""}</span>`).join("")}${free ? `<span>${plural(free, "empty socket")}</span>` : ""}</p>`;
  },
  // big: the item that is open. pic: another picture than its own
  card(it, { big, aim, pic = this.picture(it), note = "" } = {}) {
    const name = aim && it.rarity !== "UNIQUE" ? it.base : itemName(it), numbers = this.numbers(it, aim), under = [name !== it.base && it.base, it.class && it.class !== it.base && it.class].filter(Boolean).join(", ");
    const needs = [it.level > 1 && `level ${it.level}`, ...[["str", "Strength"], ["dex", "Dexterity"], ["int", "Intelligence"]].filter(([k]) => it.needs?.[k] > 0).map(([k, n]) => `${it.needs[k]} ${n}`)].filter(Boolean);
    return `<article class="item-card ${big ? "big" : ""} rarity-${it.rarity}">${pic ? `<div class="card-art">${pic}</div>` : ""}<header><h2>${esc(name)}</h2>${under ? `<p>${esc(under)}</p>` : ""}</header>
      <div class="card-body">${numbers ? `<dl class="card-nums">${numbers}</dl>` : ""}${it.missing ? "<p>Path of Building does not have this item yet, so its modifiers are unknown here.</p>" : ""}
      ${it.implicits?.length ? `<ul class="fixed">${it.implicits.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}${this.mods(it, aim)}${this.runes(it)}
      ${needs.length || this.tiers && it.itemLevel ? `<p class="card-needs">${[needs.length && `Needs ${needs.join(", ")}`, this.tiers && it.itemLevel && `${needs.length ? "item" : "Item"} level ${it.itemLevel}`].filter(Boolean).join(", ")}</p>` : ""}${note}</div></article>`;
  },
  // A unique as Path of Building describes it: its lines with their ranges
  unique: x => ({ name: x.name, base: x.base, rarity: "UNIQUE", level: x.level, mods: x.lines.map(l => ({ line: ranged(l), ignored: x.uncounted?.includes(l) })) }),
};
