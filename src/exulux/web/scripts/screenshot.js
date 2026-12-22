// Screenshots: pasted, dropped or chosen by the player, read on this computer, and always confirmed before anything changes.
const shots = {
  open: false, skills: [], // skills read and not yet accepted: { name, level, boosted, cut, supports: [{ seen, options, sure, pick }], others }
  drop: what => `<div class="shot" data-shot="${what}"><p><b>Paste a screenshot with Ctrl+V</b>, or drop a picture here.</p>
    <p class="row"><label class="button">Choose a picture<input type="file" accept="image/*" class="away" data-shot-file></label><small>It stays on your computer. The game must be in English.</small></p></div>`,

  // The file as it is: compression makes small text harder to read. Very large ones are reduced, to fit in a request
  async pack(file) {
    const whole = await new Promise((done, no) => { const r = new FileReader(); r.onload = () => done(r.result); r.onerror = no; r.readAsDataURL(file); });
    if (file.size < 14e6) return whole.split(",")[1];
    const picture = await createImageBitmap(file), canvas = document.createElement("canvas");
    canvas.width = picture.width; canvas.height = picture.height;
    canvas.getContext("2d").drawImage(picture, 0, 0);
    return canvas.toDataURL("image/jpeg", .95).split(",")[1];
  },

  async read(file, what) {
    const box = document.querySelector(`[data-shot="${what}"]`);
    if (!file?.type.startsWith("image/")) return say("This is not a picture.", true);
    if (!box || box.hasAttribute("aria-busy")) return;
    box.setAttribute("aria-busy", "true");
    if (what === "gems") $("shot-wait").textContent = "Reading your gems. The first time, Exulux downloads the icons of the game, which can take a minute.";
    try {
      let picture;
      try { picture = await this.pack(file); } catch { throw new Error("This picture cannot be read."); }
      const found = await send("screenshot", { picture, what });
      if (what === "gems") return this.keep(found.skills);
      if ($("item-text")) $("item-text").value = found.text;
      await items.check(found.text, found.doubt);
    } catch (e) { say(e.message, true); } finally { box.removeAttribute("aria-busy"); if ($("shot-wait")) $("shot-wait").textContent = ""; }
  },

  // --- gems read, to check before they are used ---
  showing() { return this.open || this.skills.length > 0; },
  gems() {
    return `<h1 class="win-title">Read a screenshot</h1><p class="win-sub">In game, open your skills and take a picture. Scroll down and take another one if they do not all fit.</p><div class="gm-rows gm-shot" data-keep="shot">${this.drop("gems")}<p id="shot-wait" role="status"></p>
      ${this.skills.length ? `<h2>Is this right?</h2><p>Left, your screenshot. Right, the gem Exulux found. Correct what is wrong, and it will know that icon next time. Tiers of a support share one icon, so check the number.</p>
        <ul class="read-skills">${this.skills.map((s, i) => this.skill(s, i)).join("")}</ul>
        <div class="gm-do">${act("shot-use", "Use these gems", undefined, "gbtn on")}${act("shot-forget", "Forget them", undefined, "gbtn")}</div>` : `<div class="gm-do">${act("shot-forget", "Close", undefined, "gbtn")}</div>`}</div>`;
  },

  skill(s, i) {
    const list = names => names.map(n => [n, n]);
    return `<li><div class="read-name">${gemPicture(s.name)}<b>${esc(s.name)}</b><label>Level <input type="number" min="1" max="40" data-read-level="${i}" value="${s.level ?? ""}" placeholder="?"></label></div>
      ${s.boosted ? `<p class="gm-dim">The game shows ${s.shown} in blue: bonuses are included. Type the level of the gem itself, or leave it empty.</p>` : ""}
      ${s.cut ? "<p class=\"gm-dim\">Its sockets are cut off in this picture, so its supports stay as they are.</p>" : s.supports.length ? `<ul>${s.supports.map((x, k) => `<li class="${x.sure ? "" : "unsure"}">
        ${x.seen ? `<img src="data:image/png;base64,${x.seen}" alt="In your screenshot" width="44" height="44">` : ""}<span class="read-found">${x.pick ? gemPicture(x.pick) : ""}</span>
        <select data-read="${i},${k}" aria-label="Support ${k + 1} of ${esc(s.name)}">${options(list(x.options), x.pick)}${
          s.others.length ? `<optgroup label="Others">${options(list(s.others.filter(n => !x.options.includes(n))), x.pick)}</optgroup>` : ""}<option value=""${x.pick ? "" : " selected"}>Leave it empty</option></select></li>`).join("")}</ul>`
        : "<p class=\"gm-dim\">No support.</p>"}</li>`;
  },

  keep(found) {
    for (const s of found) {
      s.others ??= []; s.shown = s.level;
      if (s.boosted) s.level = null;
      const mine = bench.draft.find(x => x.name === s.name)?.supports ?? [];
      for (const x of s.supports) {
        const twins = x.options.filter(n => bank.byName.get(n)?.family && bank.byName.get(n).family === bank.byName.get(x.options[0])?.family);
        x.pick = x.guess = twins.find(n => mine.includes(n)) ?? x.options[0];
      }
      const old = this.skills.findIndex(x => x.name === s.name);
      if (old < 0) this.skills.push(s); else if (!s.cut) this.skills[old] = s;
    }
    this.redraw();
    say(`${plural(found.length, "skill")} read`);
  },
  // It takes the place of the list of gems, next to the gems of the character
  redraw() {
    if (app.view !== "gems") return;
    if (aims.aiming()) { aims.on = false; return bench.ask(); }
    bench.draw();
  },
};
actions["shot-open"] = () => { shots.open = true; shots.redraw(); if (innerWidth <= 1150) $("gem-mid").scrollIntoView({ block: "start" }); };
actions["shot-forget"] = () => { shots.open = false; shots.skills = []; shots.redraw(); };
actions["shot-use"] = async () => {
  const learnt = shots.skills.flatMap(s => s.supports).filter(x => x.seen && x.pick && x.pick !== x.guess).map(x => ({ seen: x.seen, name: x.pick }));
  const found = shots.skills.map(s => ({ ...s, supports: s.supports.map(x => x.pick).filter(Boolean) }));
  if (learnt.length) await send("teach", { icons: learnt }).catch(e => say(e.message, true));
  actions["shot-forget"]();
  await bench.add(found);
  say("Gems filled in. Choose “Keep these gems” to save them.");
};
document.addEventListener("paste", e => {
  const file = [...e.clipboardData?.files ?? []].find(f => f.type.startsWith("image/"));
  if (!file || !app.me || !["gear", "gems"].includes(app.view)) return;
  e.preventDefault();
  if (app.view === "gems" && !shots.open) { shots.open = true; shots.redraw(); }
  if (app.view === "gear" && !document.querySelector("[data-shot]")) actions["find-mode"]("paste");
  shots.read(file, app.view === "gems" ? "gems" : "item");
});
document.addEventListener("change", e => {
  const { read, readLevel } = e.target.dataset ?? {};
  if (readLevel) { const n = Math.round(+e.target.value); shots.skills[readLevel].level = n >= 1 && n <= 40 ? n : null; }
  if (read) {
    const [i, k] = read.split(",");
    shots.skills[i].supports[k].pick = e.target.value;
    e.target.previousElementSibling.innerHTML = e.target.value ? gemPicture(e.target.value) : "";
  }
  if (e.target.dataset?.shotFile === undefined) return;
  shots.read(e.target.files[0], e.target.closest("[data-shot]").dataset.shot);
  e.target.value = "";
});
document.addEventListener("dragover", e => {
  const box = e.target.closest?.("[data-shot]");
  if (e.dataTransfer?.types.includes("Files")) { e.preventDefault(); box?.classList.add("aimed"); }
});
document.addEventListener("dragleave", e => e.target.closest?.("[data-shot]")?.classList.remove("aimed"));
document.addEventListener("drop", e => {
  if (!e.dataTransfer?.files.length) return;
  e.preventDefault(); // a picture dropped beside the frame must not replace the page
  const box = e.target.closest?.("[data-shot]");
  box?.classList.remove("aimed");
  if (box) shots.read(e.dataTransfer.files[0], box.dataset.shot);
});
