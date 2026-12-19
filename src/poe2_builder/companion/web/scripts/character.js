// « Character » : la fiche complète, avec les blocs des pages de guide, et de quoi la corriger.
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
    numbers.show(); equipment.show();
    $("gear-note").insertAdjacentHTML("afterend", `<p class="row"><a class="button" href="#gear">Change an item</a>${act("take-off", "Take off the selected item", undefined, "link")}</p>`);
    if (!gemEditor.open) { skills.show(); $("skill-list").insertAdjacentHTML("afterend", `<p class="after">${act("edit-gems", "Edit gems", true)}</p>`); }
    tree.show(keep);
    document.querySelector(".tree-hint").textContent = "Drag to move. Click the tree, then scroll to zoom. Gold is taken, green is suggested next.";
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
