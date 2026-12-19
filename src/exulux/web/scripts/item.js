// « Gear » : coller un objet copié dans le jeu, et savoir quoi chercher pour chaque emplacement.
const items = {
  text: "", found: null,
  LABELS: { CombinedDPS: "DPS", TotalEHP: "Effective hit pool", EnergyShield: "Energy Shield", FireResist: "Fire resistance", ColdResist: "Cold resistance",
    LightningResist: "Lightning resistance", ChaosResist: "Chaos resistance", MovementSpeedMod: "Movement speed" },
  ATTRIBUTES: { Str: "Strength", Dex: "Dexterity", Int: "Intelligence" },

  verdict(s) {
    if (s.score === undefined) return ["", "Compare the tiers yourself", "Path of Building does not measure flasks and charms one by one."];
    const against = s.current ? ` than ${s.current}` : "";
    if (s.lost.length) return ["down", "You cannot use it yet", "Wearing it would leave you short of an attribute."];
    if (Math.abs(s.dps) < .005 && Math.abs(s.ehp) < .005) return ["", "About the same", ""];
    if (s.dps > .005 && s.ehp < -.005 || s.dps < -.005 && s.ehp > .005)
      return ["", s.score > .01 ? "A trade, worth it for your priority" : "A trade, not worth it for your priority", ""];
    return s.score > 0 ? ["up", `Better${against}`, ""] : ["down", `Worse${against}`, ""];
  },

  slot(s) {
    const [kind, title, why] = this.verdict(s), number = (k, v) => k === "MovementSpeedMod" ? `${Math.round(v * 100)}%` : fmt(v) + (k.endsWith("Resist") ? "%" : "");
    return `<li><h3 class="${kind}">${esc(title)}</h3><p>${esc(s.slot)}${s.current ? `, now ${esc(s.current)}` : ", empty now"}</p>${why ? `<p>${why}</p>` : ""}
      ${s.lost.map(l => `<p class="down">${this.ATTRIBUTES[l.attribute]}: ${fmt(l.have)}, and ${fmt(l.need)} needed</p>`).join("")}
      ${s.score === undefined ? "" : effect(s.dps, s.ehp)}
      ${s.changes.length ? `<table><thead class="away"><tr><th>Stat</th><th>Now</th><th>With it</th></tr></thead><tbody>${s.changes.map(c => `<tr><th scope="row">${this.LABELS[c.key] ?? c.key}</th><td>${number(c.key, c.from)}</td><td class="${c.to > c.from ? "up" : "down"}">${number(c.key, c.to)}</td></tr>`).join("")}</tbody></table>` : ""}
      ${act("equip", "Wear it", { slot: s.slot })}</li>`;
  },

  result() {
    const f = this.found;
    if (!f) return "";
    if (!f.slots.length) return `<p>${esc(itemName(f.item))} does not fit any slot of your character. Weapons also depend on what your other hand holds.</p>`;
    return `<div class="verdict-page"><div class="card">${f.item.art ? `<img class="item-art" src="${ASSETS}/items/${esc(f.item.art)}" alt="">` : ""}${equipment.sheet(f.item)}</div>
      <div>${f.item.tooHigh ? `<p class="down">It requires level ${f.item.level}. You are level ${app.me.level}.</p>` : ""}<ul class="slots">${f.slots.map(s => this.slot(s)).join("")}</ul></div></div>`;
  },

  async check(text) {
    if (!text.trim()) return say("Paste an item first. In game, hover it and press Ctrl+C.", true);
    this.text = text;
    $("item-result").innerHTML = "<p class=\"loading\">Calculating</p>";
    try { this.found = await send("compare", { text }); } catch (e) { this.found = null; say(e.message, true); }
    if ($("item-result")) $("item-result").innerHTML = this.result();
  },
};

// Un unique garde toujours les mêmes modificateurs : soit on en trouve un mieux tiré, soit on change d'objet
const uniqueNote = g => g.rarity !== "UNIQUE" ? "" : `<p class="note">A unique always has the same modifiers. ${g.perfect
  ? `The best rolls this one can have would give ${[gain(g.perfect.dps, "damage"), gain(g.perfect.ehp, "survival")].filter(Boolean).join(" and ") || "no more damage or survival"}.`
  : "Its roll ranges are unknown here. Copy it in game with Ctrl+Alt+C to add them."} To go further, replace it with a rare that has:</p>`;

const slotRow = g => `<li><div class="gear-head"><h3>${esc(g.slot)}</h3><small class="${g.rarity}">${esc(itemName(g))}</small>${effect(g.dps, g.ehp)}</div>${socketNote(g)}${uniqueNote(g)}
  <ul class="look">${g.look.map(m => `<li><span class="mod">${esc(m.lines.join(" and "))}</span>${effect(m.dps, m.ehp)}</li>`).join("")}</ul></li>`;

views.gear = {
  html: () => `<section id="check"><h2>Is this item better?</h2>
      <p class="wide">In game, hover an item and press Ctrl+C, or Ctrl+Alt+C to include the roll ranges. Then paste it here.</p>
      <form data-form="check"><label class="away" for="item-text">Item text</label>
      <textarea id="item-text" rows="5" spellcheck="false" placeholder="Item Class: Gloves">${esc(items.text)}</textarea><p><button class="button">Compare</button></p></form>
      <form data-form="pick-unique" class="pick"><label for="unique-name">Or try a unique you do not have, with average rolls</label>
        <p class="row"><input id="unique-name" list="unique-names" autocomplete="off" placeholder="Name of a unique"><button class="button">Try it</button></p>
        <datalist id="unique-names">${app.over.uniques.map(n => `<option value="${esc(n)}">`).join("")}</datalist></form>
      <div id="item-result" aria-live="polite">${items.result()}</div></section>
    <section><h2>What to look for</h2>
      <p class="wide">Slots where a good find helps you most, first. A good find has the two best prefixes and two best suffixes you can roll at level ${app.me.level}, on the base you wear, with average rolls. The line by each slot compares it with what you wear. The line by each modifier is what it adds on its own to a blank item.</p>
      <div id="slots"><p class="loading">Calculating every slot</p></div></section>`,
  show: () => fill("slots", "gear", list => list.length ? `<ul class="slot-list">${list.map(slotRow).join("")}</ul>` : noGear),
  start() {
    $("item-text").addEventListener("paste", () => setTimeout(() => items.check($("item-text").value)));
    $("item-text").addEventListener("focus", e => e.target.select());
  },
};
actions["pick-unique"] = async () => {
  try {
    const { text } = await request("unique", { name: $("unique-name").value.trim() });
    $("item-text").value = text;
    items.check(text);
  } catch (e) { say(e.message, true); }
};
actions.check = () => items.check($("item-text").value);
actions.equip = async v => {
  const text = items.text, name = itemName(items.found.item), found = items.found;
  items.text = ""; items.found = null;
  if (!await change("equip", { slot: v.slot, text }, `${name} is now on your character`)) { items.text = text; items.found = found; }
};
