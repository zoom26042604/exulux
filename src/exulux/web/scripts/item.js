// "Gear": paste an item copied in game, and know what to look for in each slot.
const items = {
  text: "", found: null,
  LABELS: { CombinedDPS: "DPS", TotalEHP: "Effective hit pool", EnergyShield: "Energy Shield", FireResist: "Fire resistance", ColdResist: "Cold resistance",
    LightningResist: "Lightning resistance", ChaosResist: "Chaos resistance", MovementSpeedMod: "Movement speed" },
  ATTRIBUTES: { Str: "Strength", Dex: "Dexterity", Int: "Intelligence" },

  verdict(s) {
    if (s.cancels) return ["", "Not measured with your build", `“${esc(s.cancels)}” cancels something your build relies on, and Path of Building does not count that line.`];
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
    return `<li><h3 class="${kind}">${esc(title)}</h3><p>${esc(equipment.label(s.slot))}${s.current ? `, now ${esc(s.current)}` : ", empty now"}</p>${why ? `<p>${why}</p>` : ""}
      ${s.lost.map(l => `<p class="down">${this.ATTRIBUTES[l.attribute]}: ${fmt(l.have)}, and ${fmt(l.need)} needed</p>`).join("")}
      ${s.score === undefined ? "" : effect(s.dps, s.ehp)}
      ${s.changes.length ? `<table><thead class="away"><tr><th>Stat</th><th>Now</th><th>With it</th></tr></thead><tbody>${s.changes.map(c => `<tr><th scope="row">${this.LABELS[c.key] ?? c.key}</th><td>${number(c.key, c.from)}</td><td class="${c.to > c.from ? "up" : "down"}">${number(c.key, c.to)}</td></tr>`).join("")}</tbody></table>` : ""}
      ${act("equip", "Wear it", { slot: s.slot })}</li>`;
  },

  result() {
    const f = this.found;
    if (!f) return "";
    if (!f.slots.length) return `<p>${esc(itemName(f.item))} does not fit any slot of your character. Weapons also depend on what your other hand holds.</p>`;
    const doubt = !this.doubt ? "" : `<div class="doubt"><p>Read from your screenshot. Compare it with the picture before you wear it${this.doubt.length ? ", above all these lines:" : "."}</p>
      ${this.doubt.length ? `<ul>${this.doubt.map(d => `<li>${esc(d)}</li>`).join("")}</ul>` : ""}<p>Something wrong? Correct it in the text above, then compare again.</p></div>`;
    return `${doubt}<div class="verdict-page"><div class="card">${f.item.art ? `<img class="item-art" src="${ASSETS}/items/${esc(f.item.art)}" alt="">` : ""}${equipment.sheet(f.item)}</div>
      <div>${f.item.tooHigh ? `<p class="down">It requires level ${f.item.level}. You are level ${app.me.level}.</p>` : ""}<ul class="slots">${f.slots.map(s => this.slot(s)).join("")}</ul></div></div>`;
  },

  form: () => `<form data-form="check" class="paste"><p class="wide">In game, hover an item and press Ctrl+C, or Ctrl+Alt+C to include the roll ranges. Then paste it here. A screenshot works too.</p>
    ${shots.drop("item")}
    <label class="away" for="item-text">Item text</label><textarea id="item-text" rows="7" spellcheck="false" placeholder="Item Class: Gloves">${esc(items.text)}</textarea><p><button class="button">Compare</button></p></form>`,

  async check(text, doubt = null) {
    this.doubt = doubt;
    if (!text.trim()) return say("Paste an item first. In game, hover it and press Ctrl+C.", true);
    this.text = text;
    $("item-result").innerHTML = "<p class=\"loading\">Calculating</p>";
    try { this.found = await send("compare", { text }); } catch (e) { this.found = null; say(e.message, true); }
    if ($("item-result")) $("item-result").innerHTML = this.result();
  },
};

// A unique always keeps the same modifiers: either find one with better rolls, or change item
const uniqueNote = g => g.rarity !== "UNIQUE" ? "" : `<p class="note">A unique always has the same modifiers. ${g.perfect
  ? `The best rolls this one can have would give ${[gain(g.perfect.dps, "damage"), gain(g.perfect.ehp, "survival")].filter(Boolean).join(" and ") || "no more damage or survival"}.`
  : "Its roll ranges are unknown here. Copy it in game with Ctrl+Alt+C to add them."} To go further, replace it with a rare that has:</p>`;

// A modifier to look for: the range of the best tier in reach, and every other tier behind a click
const affixRow = m => {
  const row = t => `<span class="tier t${t.tier}">T${t.tier}</span><span class="mod">${t.lines.map(l => esc(ranged(l))).join("<br>")}</span>`, best = m.tiers[m.best - 1];
  if (m.tiers.length < 2) return `<li class="affix"><p>${row(best)}${effects(best.low, best.high)}</p></li>`;
  return `<li><details class="affix"><summary>${row(best)}${effects(best.low, best.high)}</summary><ul>${m.tiers.map(t => t === best ? "" : `<li${t.level > app.me.level ? " class=\"locked\"" : ""}>${row(t)}${
    t.level > app.me.level ? `<small>from item level ${t.level}</small>` : effects(t.low, t.high)}</li>`).join("")}</ul></details></li>`;
};
// A reforging bench replaces one marked modifier of a rare, once: better to mark the one that helps the least
const markNote = g => !g.mark ? "" : `<p class="note">If you reforge it, mark <span class="mod">${esc(g.mark.line)}</span>. ${
  gain(g.mark.dps, "") || gain(g.mark.ehp, "") ? `It brings you the least: ${[gain(g.mark.dps, "damage"), gain(g.mark.ehp, "survival")].filter(Boolean).join(" and ")}.` : "It brings no damage or survival that Path of Building can measure."}</p>`;
const worn = g => g.empty ? `<small>Empty, try a ${esc(g.base)}</small>` : `<small class="${g.rarity}">${esc(itemName(g))}</small>`;
const slotRow = g => `<li><div class="gear-head"><h3>${esc(equipment.label(g.slot))}</h3>${worn(g)}${effects(g.low, g.high)}</div>${socketNote(g)}${uniqueNote(g)}${markNote(g)}
  <ul class="look">${g.look.map(affixRow).join("")}</ul></li>`;

actions.check = () => items.check($("item-text").value);
actions.equip = async v => {
  const text = items.text, name = itemName(items.found.item), found = items.found, view = finder.view;
  finder.view = "list"; finder.forge = null; // back to the list once worn
  items.text = ""; items.found = null;
  if (!await change("equip", { slot: v.slot, text }, `${name} is now on your character`)) { items.text = text; items.found = found; finder.view = view === "forge" ? "item" : view; finder.panel(); }
};
