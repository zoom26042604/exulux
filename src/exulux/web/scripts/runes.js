// The sockets of a worn item with the effect of each possible rune, and the values of its modifiers.
const sockets = {
  index: 0, SHOWN: 40,
  item: () => equipment.find(bag.item),
  key() { return `runes ${bag.item} ${this.index}`; },

  html() {
    const s = this.item().sockets;
    this.index = Math.min(this.index, Math.max(0, s.count - 1));
    const slot = bag.item, index = this.index + 1, now = s.runes[this.index];
    return `<div class="gr-holes">${s.runes.map((n, i) => `<button class="slot-ring" data-act="pick-socket" data-v="${i}" aria-pressed="${i === this.index}" aria-label="Socket ${i + 1}: ${n === "None" ? "empty" : esc(n)}">${s.art?.[n] ? `<img src="${ASSETS}/items/${esc(s.art[n])}" alt="">` : ""}</button>`).join("")}
      ${s.count < s.limit ? act("set-sockets", "Add a socket", [...s.runes, "None"], "gbtn") : ""}${s.count ? act("set-sockets", "Remove this one", s.runes.filter((_, i) => i !== this.index), "gbtn") : ""}</div>
      ${!s.count ? "<p>It has no socket here. Add as many as yours has in game.</p>" : `<p>${now === "None" ? "This socket is empty." : `${esc(now)}. ${act("put-rune", "Empty this socket", "None", "gbtn")}`}</p>${bag.part(this.key(), () => send("runes", { slot, index }),
        () => `<p class="gr-lead">Most useful first, compared with an empty socket.</p><input id="rune-words" type="search" autocomplete="off" placeholder="Name or effect" aria-label="Find a rune" value="${esc(bag.words)}"><ul id="rune-list">${this.rows()}</ul>`, "Trying every rune")}`}`;
  },
  rows() {
    const now = this.item().sockets.runes[this.index], words = bag.words.toLowerCase(), later = r => r.level > app.me.level;
    const found = (bag.known(this.key()) ?? []).filter(r => [r.name, ...r.lines].join(" ").toLowerCase().includes(words)).sort((a, b) => later(a) - later(b)); // the sort keeps the order of gain within each group
    return found.slice(0, this.SHOWN).map(r => `<li class="gr-rune"><i>${r.art ? `<img src="${ASSETS}/items/${esc(r.art)}" alt="" loading="lazy">` : ""}</i><span><b>${esc(r.name)}</b><span class="MAGIC">${r.lines.map(esc).join("<br>")}</span>
      <small>${[bag.gains(r), later(r) && `needs level ${r.level}`, r.limit && `limited to ${r.limit}${r.used ? ", and you already wear one" : ""}`].filter(Boolean).join(", ")}</small></span>${r.name === now ? "<small>In this socket</small>" : act("put-rune", "Put it in", r.name, "gbtn")}</li>`).join("")
      + (found.length > this.SHOWN ? `<li><small>${found.length - this.SHOWN} more. Search to find them.</small></li>` : "") || "<li>No rune matches.</li>";
  },
  save: (runes, done) => change("sockets", { slot: bag.item, runes }, done),
};
actions["pick-socket"] = i => { sockets.index = i; bag.draw(); };
actions["set-sockets"] = runes => { sockets.index = Math.max(0, runes.length - 1); return sockets.save(runes, "Sockets saved"); };
actions["put-rune"] = name => {
  const runes = [...sockets.item().sockets.runes];
  runes[sockets.index] = name;
  return sockets.save(runes, name === "None" ? "Socket emptied" : `${name} is in`);
};

// Values of a worn item. The modifiers of a unique are fixed: only the numbers that vary can be changed.
const values = {
  html(it) {
    const unique = it.rarity === "UNIQUE", unknown = unique && it.mods.some(m => !m.known);
    const field = (m, i) => {
      if (!m.rolls.length || unique && m.known && !m.rolls.some(r => r.min !== undefined)) return `<li>${esc(m.line)}<small>never changes</small></li>`;
      let n = 0;
      const parts = m.line.split(/(-?\d[\d.]*)/).map((part, k) => {
        if (k % 2 === 0) return esc(part);
        const r = m.rolls[n], locked = unique && m.known && r?.min === undefined, html = locked || !r ? esc(part)
          : `<input type="number" step="any" value="${r.value}" data-line="${i + 1}" data-n="${n}" aria-label="${esc(m.line)}"${r.min !== undefined && unique ? ` min="${r.min}" max="${r.max}"` : ""}>`;
        n++;
        return html;
      });
      const ranges = m.rolls.filter(r => r.min !== undefined).map(r => `${r.min} to ${r.max}`);
      return `<li><span>${parts.join("")}</span>${unique && ranges.length ? `<small>${ranges.join(", ")}</small>` : ""}</li>`;
    };
    return `<form id="values" data-form="reroll" class="gr-form"><h2 class="${it.rarity}">${esc(itemName(it))}</h2><p>Write the values you see in game. ${unique ? "A unique always has the same modifiers: only these numbers change from one to another." : "To change the modifiers themselves, check the new item instead."}${
      unknown ? " Path of Building does not know the ranges of some lines. Copy the item in game with Ctrl+Alt+C to add them." : ""}</p>
      <ul class="mods flat">${it.mods.map(field).join("")}</ul>${it.quality == null ? "" : `<label>Quality <span><input type="number" name="quality" min="0" max="30" step="1" value="${it.quality}"> %</span></label><p class="gr-lead">Armourer's Scraps, Blacksmith's Whetstones, Arcanist's Etchers and Glassblower's Baubles bring it up to 20%. The game writes no quality line when it is 0.</p>`}
      <p><button class="gbtn on">Save the values</button></p></form>`;
  },
};
actions.reroll = async (_, form) => {
  const sent = {}, mods = equipment.find(bag.item).mods;
  for (const i of form.querySelectorAll("[data-line]")) (sent[i.dataset.line] ??= [])[+i.dataset.n] = +i.value;
  // Fixed numbers of a line are sent back as they are
  for (const [line, v] of Object.entries(sent)) mods[line - 1].rolls.forEach((r, n) => { v[n] ??= r.value; });
  const quality = form.elements.quality ? Math.round(+form.elements.quality.value) : undefined;
  bag.edit = false;
  await change("reroll", { slot: bag.item, values: sent, quality }, "Values saved");
};
