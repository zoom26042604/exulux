// An item found in game: pasted as text or read on a screenshot, then compared with what the character wears.
const items = {
  text: "", found: null, doubt: null, busy: false,
  LABELS: { CombinedDPS: "Damage per second", TotalEHP: "Effective hit pool", EnergyShield: "Energy Shield", FireResist: "Fire resistance", ColdResist: "Cold resistance",
    LightningResist: "Lightning resistance", ChaosResist: "Chaos resistance", MovementSpeedMod: "Movement speed" },
  ATTRIBUTES: { Str: "Strength", Dex: "Dexterity", Int: "Intelligence" },
  clear() { Object.assign(this, { text: "", found: null, doubt: null, busy: false }); },

  verdict(s) {
    if (s.cancels) return ["", "Not measured with your build", `“${esc(s.cancels)}” cancels something your build relies on, and Path of Building does not count that line.`];
    if (s.second && !s.lost.length) return ["", "For your second weapon set", "Not measured: the numbers of your character are those with weapon set I in hand."];
    if (s.score === undefined && !s.second) return ["", "Compare the tiers yourself", "Path of Building does not measure flasks and charms one by one."];
    if (s.lost.length) return ["down", "You cannot use it yet", "Wearing it would leave you short of an attribute."];
    if (Math.abs(s.dps) < .005 && Math.abs(s.ehp) < .005) return ["", "About the same", ""];
    if (s.dps > .005 && s.ehp < -.005 || s.dps < -.005 && s.ehp > .005)
      return ["", s.score > .01 ? "A trade, worth it for your priority" : "A trade, not worth it for your priority", ""];
    return s.score > 0 ? ["up", "Better", ""] : ["down", "Worse", ""];
  },
  slot(s) {
    const [kind, title, why] = this.verdict(s), number = (k, v) => k === "MovementSpeedMod" ? `${Math.round(v * 100)}%` : fmt(v) + (k.endsWith("Resist") ? "%" : "");
    return `<li><h3 class="word ${kind}">${esc(title)}</h3><p>${esc(equipment.label(s.slot))}, ${s.current ? `now ${esc(s.current)}` : "empty now"}. ${s.score === undefined ? "" : bag.gains(s)}</p>${why ? `<p>${why}</p>` : ""}
      ${s.lost.map(l => `<p class="down">${this.ATTRIBUTES[l.attribute]}: ${fmt(l.have)}, and ${fmt(l.need)} needed</p>`).join("")}
      ${s.changes.length ? `<table class="changes"><thead><tr><th scope="col">Number</th><th scope="col">Now</th><th scope="col">With it</th></tr></thead><tbody>${s.changes.map(c => `<tr><th scope="row">${this.LABELS[c.key] ?? c.key}</th><td>${number(c.key, c.from)}</td><td class="${c.to > c.from ? "up" : "down"}">${number(c.key, c.to)}</td></tr>`).join("")}</tbody></table>` : ""}
      ${act("equip", s.slot.endsWith("Swap") ? "Put it in weapon set II" : app.me.plan ? "Put it in the build" : "Wear it", { slot: s.slot }, "gbtn on")}</li>`;
  },
  // First the slot that was open, then the weapon set shown in the inventory
  rank: s => s.slot === bag.item ? 0 : s.slot.endsWith("Swap") === (equipment.set === 2) ? 1 : 2,
  slots(f) {
    return `${f.item.tooHigh ? `<p class="down">It requires level ${f.item.level}. You are level ${app.me.level}.</p>` : ""}${f.slots.length ? `<ul class="verdicts">${[...f.slots].sort((a, b) => this.rank(a) - this.rank(b)).map(s => this.slot(s)).join("")}</ul>`
      : `<p>${esc(itemName(f.item))} does not fit any slot of your character. Weapons also depend on what your other hand holds.</p>`}`;
  },

  // The text stays under the item: a mistake of a screenshot is corrected there
  form() {
    const f = this.found, doubt = this.doubt;
    return `<h1 class="win-title">${f ? "The item you found" : "Check an item"}</h1>${f ? equipment.card(f.item, { big: true }) : ""}
      ${doubt ? `<div class="gr-beside"><p>Read from your screenshot. Compare it with the picture before you wear it${doubt.length ? ", above all these lines:" : "."}</p>${doubt.length ? `<ul class="mods flat">${doubt.map(d => `<li>${esc(d)}</li>`).join("")}</ul>` : ""}<p>Something wrong? Correct it in the text below, then compare again.</p></div>` : ""}
      <form data-form="check" class="gr-form"><label for="item-text">${f ? "Its text" : "In game, point at an item and press Ctrl+C, or Ctrl+Alt+C to include the ranges. Then press Ctrl+V here."}</label>
        <textarea id="item-text" rows="${f ? 5 : 9}" spellcheck="false" placeholder="Item Class: Gloves">${esc(this.text)}</textarea><p><button class="gbtn ${f ? "" : "on"}">${f ? "Compare again" : "Compare"}</button></p></form>${shots.drop("item")}`;
  },
  answer() {
    return `<h2 class="win-title">Is it better?</h2><div class="win-body" data-keep="gear answer" aria-live="polite">${this.busy ? "<p class=\"loading\">Calculating</p>" : this.found ? this.slots(this.found) : "<p>The answer comes here: better, worse or a trade, with every number that changes.</p>"}</div>`;
  },

  async check(text, doubt = null) {
    if (!text.trim()) return say("Paste an item first. In game, point at it and press Ctrl+C.", true);
    Object.assign(this, { text, doubt, found: null, busy: true });
    bag.draw();
    let found = null;
    try { found = await send("compare", { text }); } catch (e) { say(e.message, true); }
    if (this.text !== text) return; // another item was pasted since
    this.found = found; this.busy = false;
    bag.draw();
  },
};
actions.check = () => items.check($("item-text").value);
actions.equip = async v => {
  const { text } = items, name = itemName(items.found.item), was = { tool: bag.tool, item: bag.item, mode: bag.mode };
  Object.assign(bag, { tool: null, before: null, item: v.slot, mode: "worn" });
  if (v.slot.startsWith("Weapon")) equipment.set = v.slot.endsWith("Swap") ? 2 : 1;
  if (app.me.plan) { goal.act = 0; goal.picked = true; } // the complete build is the one that changes
  if (await change("equip", { slot: v.slot, text }, `${name} is now ${app.me.plan ? "in the build" : "on your character"}`)) { items.clear(); forge.base = null; }
  else { Object.assign(bag, was); bag.draw(); }
};
