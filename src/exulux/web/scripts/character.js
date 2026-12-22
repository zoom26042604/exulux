// "Character": the full sheet, and how to correct it.
// Values of a worn item. The modifiers of a unique are fixed: only the numbers that vary can be changed.
const rollEditor = {
  open: false,
  html() {
    const it = equipment.find(equipment.chosen);
    if (!it) return "";
    const unique = it.rarity === "UNIQUE", unknown = unique && it.mods.some(m => !m.known);
    const field = (m, i) => {
      if (!m.rolls.length || unique && m.known && !m.rolls.some(r => r.min !== undefined)) return `<li><span class="text">${esc(m.line)}</span><small>never changes</small></li>`;
      let n = 0;
      const parts = m.line.split(/(-?\d[\d.]*)/).map((part, k) => {
        if (k % 2 === 0) return esc(part);
        const r = m.rolls[n], locked = unique && m.known && r?.min === undefined, html = locked || !r ? esc(part)
          : `<input type="number" step="any" value="${r.value}" data-line="${i + 1}" data-n="${n}" aria-label="${esc(m.line)}"${r.min !== undefined && unique ? ` min="${r.min}" max="${r.max}"` : ""}>`;
        n++;
        return html;
      });
      const ranges = m.rolls.filter(r => r.min !== undefined).map(r => `${r.min} to ${r.max}`);
      return `<li><span class="text">${parts.join("")}</span>${unique && ranges.length ? `<small>${ranges.join(", ")}</small>` : ""}</li>`;
    };
    return `<form data-form="reroll" class="rolls"><h3 class="${it.rarity}">Values of ${esc(itemName(it))}</h3>
      <p class="hint">${unique ? "A unique always has the same modifiers. Only these numbers change from one to another." : "To change the modifiers themselves, paste the new item on the Gear page."}${
        unknown ? " Path of Building does not know the ranges of some lines. Copy the item in game with Ctrl+Alt+C to add them." : ""}</p>
      ${it.quality == null ? "" : `<label class="quality">Quality <span><input type="number" name="quality" min="0" max="30" step="1" value="${it.quality}"> %</span><small>Armourer's Scraps, Blacksmith's Whetstones, Arcanist's Etchers and Glassblower's Baubles bring it up to 20%. The game writes no quality line when it is 0.</small></label>`}
      <ul>${it.mods.map(field).join("")}</ul><p class="row"><button class="button">Save values</button>${act("edit-rolls", "Cancel", false, "link")}</p></form>`;
  },
};
actions["edit-rolls"] = open => { rollEditor.open = open; runeEditor.open = false; $("rolls").innerHTML = open ? rollEditor.html() : ""; $("rolls").querySelector("input")?.focus(); };
actions.reroll = async (_, form) => {
  const values = {};
  for (const i of form.querySelectorAll("[data-line]")) (values[i.dataset.line] ??= [])[+i.dataset.n] = +i.value;
  // Fixed numbers of a line are sent back as they are
  const mods = equipment.find(equipment.chosen).mods;
  for (const [line, v] of Object.entries(values)) mods[line - 1].rolls.forEach((r, n) => { v[n] ??= r.value; });
  rollEditor.open = false;
  const quality = form.elements.quality ? Math.round(+form.elements.quality.value) : undefined;
  await change("reroll", { slot: equipment.chosen, values, quality }, "Values saved");
};

state.nodeActions = id => {
  if (app.view !== "passives" || T.nodes[id][5] && stage().ascendancy && T.nodes[id][5] !== stage().ascendancy) return "";
  const choice = app.me.attributes[id];
  if (!state.alloc.has(id)) return `<p class="row">${act("take", "Take it, with the path to it", { node: id })}</p>`;
  return `${choice ? `<p class="row">${["Strength", "Dexterity", "Intelligence"].map(a => act("attribute", a, { node: id, attribute: a }, a === choice ? "link chosen" : "link")).join("")}</p>` : ""}
    <p class="row">${act("refund", "Refund", { node: id })}</p>`;
};

views.character = {
  html: () => `${equipment.html()}
    ${skills.html()}
    <section id="history">${fold("history", "History", `<p>Every change is kept. Going back is a change too, so you can undo it.</p>
      <ol class="history">${app.me.history.map((h, i) => `<li><time>${esc(h.at)}</time><span>${esc(h.what)}<small>Level ${h.level}</small></span>${i ? act("restore", "Go back to this", { entry: h.id }, "link") : "<small>Now</small>"}</li>`).join("")}</ol>`)}</section>`,
  show() {
    const reopen = () => { if (rollEditor.open) actions["edit-rolls"](true); if (runeEditor.open) actions["edit-runes"](true); };
    numbers.show(app.me.plan ? "This build" : "What I wear", `/app/files/character.build?id=${app.me.id}`); equipment.show();
    $("gear-note").insertAdjacentHTML("afterend", `<p class="row"><a class="button" href="#gear">Change item</a>${act("edit-runes", "Runes", true, "link")}${act("edit-rolls", "Edit its values", true, "link")}${act("take-off", "Take it off", undefined, "link")}</p><div id="rolls"></div>`);
    $("jewels").addEventListener("click", reopen); $("gear").addEventListener("click", reopen);
    if (runeEditor.open) actions["edit-runes"](true);
    skills.show();
    $("skill-list").insertAdjacentHTML("afterend", `<p class="after"><a class="button" href="#gems">Change gems</a></p>`);
  },
  start() { equipment.start(); },
};
actions["take-off"] = () => change("equip", { slot: equipment.chosen }, `${equipment.label(equipment.chosen)} is empty`);
actions.refund = v => change("refund", v, "Passive refunded");
actions.attribute = v => change("attribute", v, `Now gives ${v.attribute}`);
actions.restore = v => change("restore", v, "Went back");
