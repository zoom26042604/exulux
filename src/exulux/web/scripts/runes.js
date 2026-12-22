// Sockets of the chosen item: how many, what they hold, and the effect of each possible rune.
const runeEditor = {
  open: false, index: 0, asked: 0,
  SHOWN: 40,

  html() {
    const it = equipment.find(equipment.chosen), s = it?.sockets;
    if (!it) return "";
    if (!s) return `<div class="rolls"><h3 class="${it.rarity}">${esc(itemName(it))}</h3><p>This item cannot have sockets.</p></div>`;
    this.index = Math.min(this.index, Math.max(0, s.count - 1));
    return `<div class="rolls"><h3 class="${it.rarity}">Sockets of ${esc(itemName(it))}</h3>
      ${s.count ? `<ul class="sockets">${s.runes.map((n, i) => `<li><button data-act="pick-socket" data-v="${i}" aria-pressed="${i === this.index}"><i>${
        s.art?.[n] ? `<img src="${ASSETS}/items/${esc(s.art[n])}" alt="">` : ""}</i><span>${n === "None" ? "Empty socket" : esc(n)}</span></button></li>`).join("")}</ul>` : "<p>It has no socket here. Add as many as yours has in game.</p>"}
      <p class="row">${s.count < s.limit ? act("set-sockets", "Add a socket", [...s.runes, "None"], "link") : ""}${
        s.count ? act("set-sockets", "Remove this socket", s.runes.filter((_, i) => i !== this.index), "link") : ""}${act("edit-runes", "Close", false, "link")}</p>
      ${s.count ? "<div id=\"rune-list\"><p class=\"loading\">Calculating every rune</p></div>" : ""}</div>`;
  },

  row(r, current) {
    const notes = [r.level > app.me.level && `needs level ${r.level}`, r.limit && `limited to ${r.limit}${r.used ? ", and you already wear one" : ""}`].filter(Boolean).join(", ");
    return `<li><i>${r.art ? `<img src="${ASSETS}/items/${esc(r.art)}" alt="" loading="lazy">` : ""}</i><div><b>${esc(r.name)}</b>
      <span class="mod">${r.lines.map(esc).join("<br>")}</span>${notes ? `<small>${notes}</small>` : ""}</div>${effect(r.dps, r.ehp)}
      ${r.name === current ? "<small>In this socket</small>" : act("put-rune", "Put it in", r.name, "link")}</li>`;
  },

  async load() {
    const it = equipment.find(equipment.chosen), turn = ++this.asked;
    if (!it?.sockets?.count) return;
    const current = it.sockets.runes[this.index];
    let list;
    try { list = await send("runes", { slot: equipment.chosen, index: this.index + 1 }); } catch (e) { return say(e.message, true); }
    if (turn !== this.asked || !$("rune-list")) return;
    const later = r => r.level > app.me.level;
    list.sort((a, b) => later(a) - later(b)); // the sort keeps the order of gain within each group
    $("rune-list").innerHTML = `<label>Find a rune <input id="rune-find" type="search" autocomplete="off" placeholder="Name or effect"></label>
      <p class="hint">Most useful first, compared with an empty socket.</p>${current === "None" ? "" : `<p>${act("put-rune", "Empty this socket", "None", "link")}</p>`}
      <ul class="rune-list"></ul><p class="hint" id="rune-more"></p>`;
    const draw = () => {
      const words = $("rune-find").value.toLowerCase(), found = list.filter(r => [r.name, ...r.lines].join(" ").toLowerCase().includes(words));
      document.querySelector(".rune-list").innerHTML = found.slice(0, this.SHOWN).map(r => this.row(r, current)).join("") || "<li>No rune matches.</li>";
      $("rune-more").textContent = found.length > this.SHOWN ? `${found.length - this.SHOWN} more. Search to find them.` : "";
    };
    $("rune-find").addEventListener("input", draw);
    draw();
  },
};

const saveRunes = (runes, done) => change("sockets", { slot: equipment.chosen, runes }, done);
actions["edit-runes"] = open => {
  runeEditor.open = open; rollEditor.open = false;
  $("rolls").innerHTML = open ? runeEditor.html() : "";
  if (open) return runeEditor.load();
};
actions["pick-socket"] = i => { runeEditor.index = i; return actions["edit-runes"](true); };
actions["set-sockets"] = runes => { runeEditor.index = Math.max(0, runes.length - 1); return saveRunes(runes, "Sockets saved"); };
actions["put-rune"] = name => {
  const runes = [...equipment.find(equipment.chosen).sockets.runes];
  runes[runeEditor.index] = name;
  return saveRunes(runes, name === "None" ? "Socket emptied" : `${name} is in`);
};
actions["choose-rune"] = slot => {
  equipment.chosen = slot; runeEditor.open = true;
  runeEditor.index = Math.max(0, equipment.find(slot).sockets.runes.indexOf("None"));
  if (app.view === "gear") actions["edit-runes"](true); else location.hash = "gear";
  setTimeout(() => $("rolls")?.scrollIntoView({ block: "center" }), 50);
};
// Empty socket on a worn item: often the easiest gain
const socketNote = g => g.sockets?.runes.includes("None") ? `<p class="note">It has an empty socket. ${act("choose-rune", "Choose a rune", g.slot, "link")}</p>` : "";
