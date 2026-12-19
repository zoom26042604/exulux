// « Character » : la fiche complète, et de quoi la corriger.
const gemEditor = {
  open: false,
  field: (name, support) => `<input list="${support ? "supports" : "gems"}-names" value="${esc(name)}" aria-label="${support ? "Support gem" : "Skill gem"}" placeholder="${support ? "Support" : "Skill gem"}"${support ? " data-support" : " data-skill"}>`,
  row: s => `<li><div>${gemEditor.field(s.name)}<label>Level <input type="number" min="1" max="40" value="${s.level ?? ""}" placeholder="auto" data-level></label>
      ${act("drop-gem", "Remove", undefined, "link")}</div><div>${[0, 1, 2, 3, 4].map(i => gemEditor.field(s.supports[i] ?? "", true)).join("")}</div></li>`,
  html: () => `<form data-form="save-gems"><p>Leave the level on auto to use the highest one your character level allows.</p><ul class="gem-form" id="gem-form">${app.me.skills.map(gemEditor.row).join("")}</ul>
    <p class="row"><button class="button">Save gems</button>${act("add-gem", "Add a skill")}${act("edit-gems", "Cancel", false, "link")}</p>
    ${[["gems", app.over.gems.skills], ["supports", [...app.over.gems.supports, ...app.over.gems.skills]]].map(([id, names]) => `<datalist id="${id}-names">${names.map(n => `<option value="${esc(n)}">`).join("")}</datalist>`).join("")}</form>`,
  read: () => [...$("gem-form").children].map(li => ({ name: li.querySelector("[data-skill]").value.trim(), level: +li.querySelector("[data-level]").value || null,
    supports: [...li.querySelectorAll("[data-support]")].map(i => i.value.trim()).filter(Boolean) })).filter(s => s.name),
};

// Valeurs d'un objet porté. Les modificateurs d'un unique sont fixes : seuls les nombres qui varient se changent.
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
      <ul>${it.mods.map(field).join("")}</ul><p class="row"><button class="button">Save values</button>${act("edit-rolls", "Cancel", false, "link")}</p></form>`;
  },
};
actions["edit-rolls"] = open => { rollEditor.open = open; runeEditor.open = false; $("rolls").innerHTML = open ? rollEditor.html() : ""; $("rolls").querySelector("input")?.focus(); };
actions.reroll = async (_, form) => {
  const values = {};
  for (const i of form.querySelectorAll("[data-line]")) (values[i.dataset.line] ??= [])[+i.dataset.n] = +i.value;
  // Les nombres fixes d'une ligne sont renvoyés tels quels
  const mods = equipment.find(equipment.chosen).mods;
  for (const [line, v] of Object.entries(values)) mods[line - 1].rolls.forEach((r, n) => { v[n] ??= r.value; });
  rollEditor.open = false;
  await change("reroll", { slot: equipment.chosen, values }, "Values saved");
};

state.nodeActions = id => {
  if (app.view !== "character" || T.nodes[id][5] && T.nodes[id][5] !== stage().ascendancy) return "";
  const choice = app.me.attributes[id];
  if (!state.alloc.has(id)) return `<p class="row">${act("take", "Take it, with the path to it", { node: id })}</p>`;
  return `${choice ? `<p class="row">${["Strength", "Dexterity", "Intelligence"].map(a => act("attribute", a, { node: id, attribute: a }, a === choice ? "link chosen" : "link")).join("")}</p>` : ""}
    <p class="row">${act("refund", "Refund", { node: id })}</p>`;
};

views.character = {
  html: () => `${equipment.html()}
    ${gemEditor.open ? `<section id="skills"><h2>Skill gems</h2>${gemEditor.html()}</section>` : `${skills.html()}`}
    ${tree.html()}
    <section id="history"><h2>History</h2><p>Every change is kept. Going back is a change too, so you can undo it.</p>
      <ol class="history">${app.me.history.map((h, i) => `<li><time>${esc(h.at)}</time><span>${esc(h.what)}<small>Level ${h.level}</small></span>${i ? act("restore", "Go back to this", { entry: h.id }, "link") : "<small>Now</small>"}</li>`).join("")}</ol></section>`,
  show(keep) {
    numbers.show(`Level ${app.me.level}`, `/app/files/character.build?id=${app.me.id}`); equipment.show();
    $("gear-note").insertAdjacentHTML("afterend", `<p class="row"><a class="button" href="#gear">Change item</a>${act("edit-runes", "Runes", true, "link")}${act("edit-rolls", "Edit its values", true, "link")}${act("take-off", "Take it off", undefined, "link")}</p><div id="rolls"></div>`);
    $("gear").addEventListener("click", () => { if (rollEditor.open) actions["edit-rolls"](true); if (runeEditor.open) actions["edit-runes"](true); });
    if (runeEditor.open) actions["edit-runes"](true);
    if (!gemEditor.open) { skills.show(); $("skill-list").insertAdjacentHTML("afterend", `<p class="after">${act("edit-gems", "Edit gems", true)}</p>`); }
    tree.show(keep);
    const p = app.me.points;
    $("points").textContent = `${p.spent} of ${p.earned} points used${p.free > 0 ? `, ${p.free} to spend` : ""}. Click a passive to take or refund it.`;
  },
  start() { equipment.start(); tree.start(); },
};

actions["edit-gems"] = open => { gemEditor.open = open; draw(true); };
actions["add-gem"] = () => { $("gem-form").insertAdjacentHTML("beforeend", gemEditor.row({ name: "", supports: [] })); $("gem-form").lastElementChild.querySelector("input").focus(); };
actions["drop-gem"] = (_, el) => el.closest("li").remove();
actions["save-gems"] = async () => {
  const list = gemEditor.read();
  gemEditor.open = false;
  if (!await change("skills", { skills: list }, "Gems saved")) gemEditor.open = true;
};
actions["take-off"] = () => change("equip", { slot: equipment.chosen }, `${equipment.chosen} is empty`);
actions.refund = v => change("refund", v, "Passive refunded");
actions.attribute = v => change("attribute", v, `Now gives ${v.attribute}`);
actions.restore = v => change("restore", v, "Went back");
