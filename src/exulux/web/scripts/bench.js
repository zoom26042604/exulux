// "Gems": the chosen skill with its sockets around it, and every gem to fill them. Nothing is saved until the player keeps it.
const bank = { gems: null, uniques: null, bases: null, waiting: null,
  load() { // every gem and item known to Path of Building, asked once
    return this.waiting ??= request("bank").then(all => {
      const index = list => new Map(list.map(x => [x.key ?? x.name, x]));
      this.gems = all.gems.map(g => ({ ...g, pic: `/art/${g.support ? "support" : "skill"}/${encodeURIComponent(g.name)}` }));
      for (const g of this.gems) if (!B.gems[g.name]?.art && !B.gems[g.name]?.icon) B.gems[g.name] = g;
      this.byName = index(this.gems); this.uniques = index(all.uniques); this.bases = index(all.bases);
    }).catch(e => { this.waiting = null; throw e; });
  },
};
// A picture that is missing leaves its place to the attribute colour
const gemPicture = name => {
  const g = bank.byName?.get(name) ?? B.gems[name];
  return g?.pic ? `<img class="gem-art${g.support ? "" : " skill-icon"}" src="${esc(g.pic)}" alt="" width="78" height="78" loading="lazy" draggable="false" data-cut="${attribute(g)}">` : gemArt(g);
};
document.addEventListener("error", e => {
  const cut = e.target.dataset?.cut;
  if (cut) e.target.outerHTML = `<i class="gem-cut ${cut}" aria-hidden="true"></i>`;
  else if (e.target.dataset?.gone !== undefined) e.target.remove();
}, true);

const SOCKETS = 5;
const bench = {
  who: null, draft: [], skill: 0, target: 0, // target: number of a socket, "skill" (the gem itself) or "new"
  words: "", cut: "", tag: "", triggered: false, lineage: true, list: null, result: null, turn: 0, SHOWN: 60, more: 0,

  saved: null, // the character's gems when the draft was made from them
  follow: null, // { skill, how }: the change the guide above is making

  // The character's gems can change elsewhere: in the guide above, on the Now page, in the history
  open() {
    const f = this.follow, moved = this.saved !== JSON.stringify(app.me.skills);
    if (this.who !== app.me.id) this.reset();
    else if (moved && f && JSON.stringify(this.clean()) !== this.saved) { // gems are being tried: they stay, with the change
      const list = this.clean();
      f.how(list);
      this.draft = list.map(s => ({ ...s, supports: this.five(s.supports) }));
      this.saved = JSON.stringify(app.me.skills);
    } else if (moved) this.reset();
    if (moved && f) this.skill = Math.max(0, this.draft.findIndex(s => s.name === f.skill));
    if (moved) { this.result = this.list = null; this.target = this.draft.length ? this.free() : "new"; }
  },
  reset() {
    this.who = app.me.id; this.saved = JSON.stringify(app.me.skills); this.result = this.list = null; this.target = 0; this.more = 0;
    this.draft = app.me.skills.map(s => ({ name: s.name, level: s.level, supports: this.five(s.supports), ...(s.part && { part: s.part }) }));
    this.skill = Math.min(this.skill, Math.max(0, this.draft.length - 1));
    if (!this.draft.length) this.target = "new";
    else this.target = this.free();
  },
  five: list => Array.from({ length: Math.max(SOCKETS, list.length) }, (_, i) => list[i] ?? null),
  free() { return Math.max(0, this.draft[this.skill].supports.indexOf(null)); },
  clean() { return this.draft.map(s => ({ ...s, supports: s.supports.filter(Boolean) })); },
  changed() { return JSON.stringify(this.clean()) !== JSON.stringify(app.me.skills); },
  picksSkill() { return typeof this.target !== "number" || this.triggered; },

  html: () => `<section id="gem-shot" class="gem-shot">${shots.gems()}</section><section id="goal-gems"></section><section id="bench" class="bench"><div class="my-gems"><h2>${app.me.plan ? "Gems of this build" : "Gems on your character"}</h2><p class="hint wide">${app.me.plan ? "Try" : "What you take in the guide shows here. You can also try"} other gems: nothing changes until you choose “Keep these gems”.</p></div><div id="rail" class="rail"></div><div id="stage" class="stage"></div>
    <div id="vault" class="vault"></div></section>`,

  rail() {
    return `<ul>${this.draft.map((s, i) => `<li><button data-act="bench-skill" data-v="${i}" data-drop-skill="${i}" aria-pressed="${i === this.skill && this.target !== "new"}">${gemPicture(s.name)}
      <span><b>${esc(s.name)}</b><i class="pips" role="img" aria-label="${s.supports.filter(Boolean).length} supports">${s.supports.map(x => `<i class="${x ? attribute(bank.byName.get(x)) : "off"}"></i>`).join("")}</i></span></button></li>`).join("")}
      <li><button data-act="bench-new" aria-pressed="${this.target === "new"}"><i class="plus" aria-hidden="true">+</i><span><b>Add a skill</b></span></button></li></ul>
      <p>${act("shot-open", "Read a screenshot", undefined, "link")}</p>`;
  },

  // Sockets stand on a circle, the first at the top
  spot: i => { const a = -Math.PI / 2 + i * 2 * Math.PI / SOCKETS; return [50 + 39 * Math.cos(a), 50 + 39 * Math.sin(a)]; },

  stage() {
    if (this.target === "new" || !this.draft.length) return `<div class="empty-stage"><h3>Choose a skill</h3><p>Pick one in the list. Its sockets will open here.</p>${
      this.draft.length ? act("bench-skill", "Back to my skills", this.skill, "link") : ""}</div>`;
    const s = this.draft[this.skill], misfit = new Set(this.result?.now?.misfit), on = s.supports[this.target];
    const told = this.target === "skill" ? s.name : on, g = told && bank.byName.get(told);
    return `<div class="ring">
      <svg viewBox="0 0 100 100" aria-hidden="true">${s.supports.slice(0, SOCKETS).map((x, i) => { const [a, b] = this.spot(i); return `<line x1="50" y1="50" x2="${a}" y2="${b}" class="${x ? "on" : ""}"/>`; }).join("")}</svg>
      <button class="heart" data-act="bench-target" data-v='"skill"' data-drop-skill="${this.skill}" aria-pressed="${this.target === "skill"}" aria-label="${esc(s.name)}, change this skill">${gemPicture(s.name)}</button>
      ${s.supports.slice(0, SOCKETS).map((x, i) => { const [a, b] = this.spot(i);
        return `<button class="socket${x ? " full" : ""}${misfit.has(x) ? " misfit" : ""}" style="--at-x:${a}%;--at-y:${b}%" data-act="bench-target" data-v="${i}" data-drop="${i}" ${x ? `draggable="true" data-from="${i}"` : ""}
          aria-pressed="${this.target === i}" aria-label="Socket ${i + 1}, ${x ? esc(x) : "empty"}">${x ? gemPicture(x) : ""}</button>`; }).join("")}</div>
      <div class="about"><h3 class="${told ? attribute(g) : ""}">${esc(told ?? "Empty socket")}</h3>
        ${on && this.target !== "skill" ? `<p>${esc(g?.text ?? "")}</p>${misfit.has(on) ? `<p class="down">This does nothing for ${esc(s.name)}.</p>` : ""}<p class="row">${act("bench-empty", "Take it out", undefined, "link")}</p>`
          : this.target === "skill" ? `<p>${esc(g?.text ?? "")}</p><p class="row"><label>Level <input type="number" min="1" max="40" id="bench-level" value="${s.level ?? ""}" placeholder="${this.result?.now?.level ?? "auto"}"></label>${act("bench-drop", "Remove this skill", undefined, "link")}</p>`
          : `<p>Pick a support, or drag one here.${this.orb(this.target)}</p>`}</div>
      <div id="bench-numbers" aria-live="polite">${this.numbers()}</div>`;
  },

  // What opens a socket after the first two
  orb(i) {
    const step = app.over.drops.supportSockets?.find(([, n]) => n === i + 1);
    return step && goal.ORBS[i + 1] ? ` This socket needs a ${goal.ORBS[i + 1]} Jeweller's Orb, which drops from level ${step[0]} areas.` : "";
  },

  numbers() {
    const r = this.result, keep = this.changed();
    const line = (label, key, invert) => {
      const a = r?.before?.[key], b = r?.now?.[key];
      if (b === undefined || !b && !a) return "";
      const moved = a !== undefined && Math.abs(a - b) >= .5;
      return `<li><span>${label}</span><b data-count="${b}">${fmt(b)}</b><small class="${moved ? b > a !== !!invert ? "up" : "down" : ""}">${moved ? `was ${fmt(a)}` : ""}</small></li>`;
    };
    const rise = r?.before?.dps ? r.now.dps / r.before.dps - 1 : 0;
    return `${r ? `<div class="power"><b data-count="${r.now.dps}">${fmt(r.now.dps)}</b><span>damage per second</span>${gain(rise, "on today")}</div>
      ${this.parts(r.now)}<ul>${line("Effective hit pool", "ehp")}${line("Mana cost", "mana", true)}${line("Spirit left", "spirit")}</ul>` : "<p class=\"loading\">Calculating</p>"}
      <p class="row">${keep ? `${act("bench-keep", "Keep these gems")}${act("bench-cancel", "Undo all", undefined, "link")}` : "<small>These are the gems you have now.</small>"}</p>`;
  },

  // Hits of a skill: the one that prepares the combo, and the one that pays. Every gain is counted on the chosen one
  parts(now) {
    if (!(now.parts?.length > 1)) return "";
    return `<div class="parts" role="group" aria-label="Hit that counts">${now.parts.map(p => `<button data-act="bench-part" data-v="${value(p.key)}" aria-pressed="${p.key === now.part}">
      <span>${esc(p.label)}</span><b>${p.hit >= 1 ? fmt(p.hit) : fmt(p.dps)}</b><small>${p.hit >= 1 ? "a hit" : "per second"}</small></button>`).join("")}</div>
      <small>All advice counts the hit you choose here.</small>`;
  },

  // Numbers roll from the old value to the new one
  roll(old) {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    document.querySelectorAll("#bench-numbers [data-count]").forEach((el, i) => {
      const to = +el.dataset.count, from = old[i], start = performance.now();
      if (from === undefined || Math.abs(from - to) < 1) return;
      const tick = t => {
        const k = Math.min(1, (t - start) / 450);
        el.textContent = fmt(from + (to - from) * (1 - (1 - k) ** 3));
        if (k < 1 && el.isConnected) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  },

  vault() {
    const s = this.draft[this.skill], skill = this.picksSkill(), meta = typeof this.target === "number" && bank.byName.get(s?.name)?.meta;
    const tags = skill ? ["Attack", "Spell", "Minion", "Persistent", "Totem", "Warcry", "Mark", "Meta"] : [];
    return `<div class="vault-head"><h3>${this.target === "new" ? "Every skill" : skill && !this.triggered ? `Replace ${esc(s.name)}` : this.triggered ? `Skills for ${esc(s.name)} to use` : `Supports for ${esc(s.name)}`}</h3>
      ${meta ? act("bench-triggered", this.triggered ? "Show supports" : "Show skills it can use", !this.triggered, "link") : ""}
      <input type="search" id="vault-find" placeholder="Name, tag or effect" aria-label="Find a gem" value="${esc(this.words)}" autocomplete="off">
      <div class="cuts" role="group" aria-label="Attribute">${[["str", "Strength"], ["dex", "Dexterity"], ["int", "Intelligence"]].map(([k, n]) => `<button class="${k}" data-act="vault-cut" data-v='"${k}"' aria-pressed="${this.cut === k}" aria-label="${n}" title="${n}"><i class="gem-cut ${k}"></i></button>`).join("")}</div></div>
      ${tags.length ? `<p class="row tags">${tags.map(t => act("vault-tag", t, t, this.tag === t ? "link chosen" : "link")).join("")}</p>` : `<p class="hint"><span id="vault-hint"></span> ${act("vault-lineage", this.lineage ? "Hide lineage gems" : "Show lineage gems", undefined, "link")}</p>`}
      <ul class="gems" id="vault-list"></ul><p id="vault-more"></p>`;
  },

  found() {
    const words = this.words.toLowerCase().split(/\s+/).filter(Boolean), skill = this.picksSkill();
    const ranked = skill ? bank.gems.filter(g => !g.support && (!this.tag || (g.tags ?? "").includes(this.tag) || g.type === this.tag)).map(g => ({ g }))
      : (this.list ?? []).map(r => ({ ...r, g: bank.byName.get(r.name) })).filter(r => r.g && (this.lineage || !r.g.lineage));
    const text = g => `${g.name} ${g.tags} ${g.text}`.toLowerCase();
    const all = ranked.filter(({ g }) => (!this.cut || attribute(g) === this.cut) && words.every(w => text(g).includes(w)));
    const later = x => (x.g.from ?? 0) > app.me.level || skill && !x.g.tier;
    if (!skill) all.sort((a, b) => later(a) - later(b)); // what cannot drop yet comes last, still most useful first
    return skill ? all.sort((a, b) => later(a) - later(b) || a.g.name.localeCompare(b.g.name)) : all;
  },

  tiles() {
    const list = $("vault-list");
    if (!list) return;
    const skill = this.picksSkill(), all = this.found(), shown = this.SHOWN + this.more, here = this.draft[this.skill]?.supports ?? [];
    list.innerHTML = all.slice(0, shown).map(({ g, dps, ehp, clash }) => {
      const note = skill && !g.tier ? "<small>not from an uncut gem</small>" : skill ? g.from > app.me.level ? `<small>level ${g.from}</small>` : "" : clash ? `<small>replaces ${esc(clash)}</small>`
        : Math.abs(dps) >= .0005 ? `<span class="${dps > 0 ? "up" : "down"}">${percent(dps)}</span>` : Math.abs(ehp) >= .0005 ? `<span class="${ehp > 0 ? "up" : "down"}">${percent(ehp)} life</span>` : "<small>not measured</small>";
      const later = !skill && g.from > app.me.level ? `<small>from level ${g.from}</small>` : "";
      return `<li><button draggable="true" data-act="bench-put" data-v="${value(g.name)}" data-gem="${esc(g.name)}" data-hover${g.lineage ? " class=\"lineage\"" : ""} aria-pressed="${!skill && here.includes(g.name)}">${gemPicture(g.name)}<b>${esc(g.name)}</b>${note}${later}</button></li>`;
    }).join("") || (this.list || skill ? "<li class=\"none\">No gem matches.</li>" : "<li class=\"none loading\">Trying every support on your skill</li>");
    $("vault-more").innerHTML = all.length > shown ? act("vault-more", `Show more (${all.length - shown} left)`, undefined, "link") : "";
    if ($("vault-hint")) $("vault-hint").textContent = this.list ? `${this.list.length} supports work with it. The gain is compared with this socket empty.` : "";
  },

  draw() {
    if (!$("bench")) return;
    const old = [...document.querySelectorAll("#bench-numbers [data-count]")].map(e => +e.dataset.count);
    $("rail").innerHTML = this.rail(); $("stage").innerHTML = this.stage(); $("vault").innerHTML = this.vault();
    this.tiles();
    return old;
  },

  // Only the last question counts: answers to older ones are dropped
  async ask() {
    const turn = ++this.turn, fresh = () => turn === this.turn && $("bench") && this.who === app.me?.id;
    this.draw();
    if (this.target === "new" || !this.draft.length) return;
    const skills = this.clean(), index = this.skill, at = this.target;
    $("vault").setAttribute("aria-busy", "true");
    try {
      const old = [...document.querySelectorAll("#bench-numbers [data-count]")].map(e => +e.dataset.count);
      const result = await send("bench", { skills, index });
      if (!fresh()) return;
      this.result = result;
      $("stage").innerHTML = this.stage();
      this.roll(old);
      if (typeof at !== "number" || this.triggered) return;
      const list = await send("supports", { skills, index, without: this.draft[index].supports[at] ?? "" });
      if (!fresh()) return;
      this.list = list;
      this.tiles();
    } catch (e) {
      if (!fresh()) return;
      const bad = `<p class="down">${esc(e.message)}</p>`;
      if (!this.result) $("bench-numbers").innerHTML = bad; // nothing stays on "Calculating"
      if ($("vault-list") && !this.list) $("vault-list").innerHTML = `<li>${bad}</li>`;
      say(e.message, true);
    } finally { if (fresh()) $("vault").removeAttribute("aria-busy"); }
  },

  // Gems read in a screenshot: they replace those of the same skill, and the other skills stay
  add(found) {
    for (const f of found) {
      let s = this.draft.find(x => x.name === f.name);
      if (!s) this.draft.push(s = { name: f.name, level: null, supports: this.five([]) });
      if (f.level) s.level = f.level;
      if (!f.cut) s.supports = this.five([...new Set(f.supports)]);
    }
    this.skill = this.draft.findIndex(x => x.name === found[0].name);
    this.target = this.free(); this.list = this.result = null;
    return this.ask();
  },

  put(name, at = this.target) {
    const g = bank.byName.get(name);
    if (at === "new" || !this.draft.length) {
      this.draft.push({ name, level: null, supports: this.five([]) });
      this.skill = this.draft.length - 1; this.target = 0; this.list = null; this.result = null; this.words = this.tag = "";
    } else if (at === "skill") {
      this.draft[this.skill].name = name; delete this.draft[this.skill].part; this.draft[this.skill].level = null; this.target = this.free(); this.list = null; this.words = this.tag = "";
    } else {
      const s = this.draft[this.skill].supports, twin = s.findIndex((x, i) => x && i !== at && (x === name || g?.family && bank.byName.get(x)?.family === g.family));
      if (twin >= 0) s[twin] = null;
      s[at] = name;
      this.lit = at;
      const next = s.indexOf(null);
      this.target = next >= 0 ? next : at; this.triggered = false;
    }
    this.more = 0;
    return this.ask();
  },
};

views.gems = {
  html: bench.html,
  async show() {
    try { await bank.load(); } catch (e) { return say(e.message, true); }
    if (!$("bench")) return;
    goal.showGems(); bench.open(); bench.ask();
  },
  start() {
    const root = $("bench");
    root.addEventListener("input", e => { if (e.target.id === "vault-find") { bench.words = e.target.value; bench.more = 0; bench.tiles(); } });
    root.addEventListener("change", e => {
      if (e.target.id !== "bench-level") return;
      const n = +e.target.value;
      bench.draft[bench.skill].level = n >= 1 && n <= 40 ? Math.round(n) : null;
      bench.ask();
    });
    // Drag: a gem of the list into a socket, a socket onto another, or a socket back to the list
    let held = null;
    const over = e => { const el = e.target.closest("[data-drop],[data-drop-skill],.vault"); if (!held || !el) return null;
      const socket = el.dataset.drop !== undefined, skill = el.dataset.dropSkill !== undefined;
      return socket && (held.from !== undefined || held.support || bank.byName.get(bench.draft[bench.skill].name)?.meta) || skill && held.support === false && el.classList.contains("heart")
        || skill && held.support && !el.classList.contains("heart") || el.classList.contains("vault") && held.from !== undefined ? el : null; };
    root.addEventListener("dragstart", e => {
      const el = e.target.closest("[draggable]");
      if (!el) return;
      held = el.dataset.from !== undefined ? { from: +el.dataset.from } : { name: el.dataset.gem, support: !!bank.byName.get(el.dataset.gem)?.support };
      e.dataTransfer.setData("text/plain", el.dataset.gem ?? ""); e.dataTransfer.effectAllowed = "move";
      const picture = el.querySelector(".gem-art");
      if (picture) e.dataTransfer.setDragImage(picture, picture.clientWidth / 2, picture.clientHeight / 2);
      details.hide(true); root.classList.add("dragging");
    });
    root.addEventListener("dragover", e => {
      const el = over(e);
      root.querySelectorAll(".aimed").forEach(x => x !== el && x.classList.remove("aimed"));
      if (el) { e.preventDefault(); el.classList.add("aimed"); }
    });
    root.addEventListener("dragend", () => { held = null; root.classList.remove("dragging"); root.querySelectorAll(".aimed").forEach(x => x.classList.remove("aimed")); });
    root.addEventListener("drop", e => {
      const el = over(e), what = held;
      held = null; root.classList.remove("dragging");
      if (!el) return;
      e.preventDefault();
      const s = bench.draft[bench.skill].supports;
      if (what.from !== undefined) {
        if (el.dataset.drop !== undefined) [s[what.from], s[+el.dataset.drop]] = [s[+el.dataset.drop], s[what.from]];
        else { s[what.from] = null; bench.target = what.from; }
        return bench.ask();
      }
      if (el.dataset.drop !== undefined) return bench.put(what.name, +el.dataset.drop);
      if (what.support) { bench.skill = +el.dataset.dropSkill; return bench.put(what.name, bench.free()); }
      bench.put(what.name, "skill");
    });
  },
};
const aim = change => { change(); bench.more = 0; bench.triggered = false; return bench.ask(); };
actions["bench-skill"] = i => aim(() => { if (i !== bench.skill) bench.list = bench.result = null; bench.skill = i; bench.target = bench.free(); });
actions["bench-new"] = () => aim(() => { bench.target = "new"; bench.words = ""; });
actions["bench-target"] = at => aim(() => { if (typeof bench.target !== typeof at) bench.words = bench.tag = ""; bench.target = at; });
actions["bench-part"] = key => { bench.draft[bench.skill].part = key; bench.list = null; return bench.ask(); };
actions["bench-put"] = name => bench.put(name);
actions["bench-empty"] = () => aim(() => { bench.draft[bench.skill].supports[bench.target] = null; });
actions["bench-drop"] = () => aim(() => { bench.draft.splice(bench.skill, 1); bench.skill = 0; bench.list = bench.result = null; bench.target = bench.draft.length ? bench.free() : "new"; });
actions["bench-triggered"] = on => { bench.triggered = on; return bench.ask(); };
actions["bench-cancel"] = () => { bench.reset(); return bench.ask(); };
actions["bench-keep"] = async () => { if (await change("skills", { skills: bench.clean() }, "Gems kept")) { bench.who = null; bench.open(); bench.ask(); } };
actions["vault-cut"] = cut => { bench.cut = bench.cut === cut ? "" : cut; bench.more = 0; $("vault").innerHTML = bench.vault(); bench.tiles(); };
actions["vault-tag"] = tag => { bench.tag = bench.tag === tag ? "" : tag; bench.more = 0; $("vault").innerHTML = bench.vault(); bench.tiles(); };
actions["vault-lineage"] = () => { bench.lineage = !bench.lineage; bench.more = 0; $("vault").innerHTML = bench.vault(); bench.tiles(); };
actions["vault-more"] = () => { bench.more += 120; bench.tiles(); };
