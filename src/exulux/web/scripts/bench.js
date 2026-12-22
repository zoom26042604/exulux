// The gems of the character: every skill with its sockets, every gem to fill them, and what a change brings. Nothing is saved until the player keeps it.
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
  asked: null, // name of the skill another page wants to open here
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
    const i = this.draft.findIndex(s => s.name === this.asked);
    if (i >= 0) { this.aim(i, "skill"); this.target = this.free(); }
    this.asked = null;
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
  here: () => $("gem-left") && !aims.aiming(), // the page shows these gems, and not the guide

  // --- left: the skills, each with its sockets ---
  entry(s, i) {
    const on = i === this.skill && this.target !== "new", bad = new Set(on ? this.result?.now?.misfit : []), n = s.supports.filter(Boolean).length;
    const level = s.level ?? (on ? this.result?.now?.level : null) ?? stage().skills.find(([g]) => g.name === s.name)?.[0].level;
    const socket = (x, k) => `<button class="slot-ring ${x ? `has gm-${attribute(bank.byName.get(x))}` : ""} ${bad.has(x) ? "bad" : ""}" data-act="bench-at" data-v="[${i},${k}]" data-drop="${i},${k}" ${x ? `draggable="true" data-from="${i},${k}" data-gem="${esc(x)}" data-hover` : ""}
      aria-pressed="${on && this.target === k}" aria-label="Socket ${k + 1} of ${esc(s.name)}, ${x ? esc(x) : "empty"}">${x ? gemPicture(x) : ""}</button>`;
    return `<li class="gm-entry ${on ? "on" : ""}"><button class="gm-head" data-act="bench-at" data-v="[${i},&quot;skill&quot;]" data-drop-skill="${i}" aria-pressed="${on && this.target === "skill"}"><span class="gm-square">${gemPicture(s.name)}</span>
        <span class="gm-name"><b>${esc(s.name)}</b><small class="${bad.size ? "down" : ""}">${bad.size ? `${plural(bad.size, "support")} ${bad.size > 1 ? "do" : "does"} nothing here` : n ? plural(n, "support") : "no support"}</small></span>${level ? `<span class="gm-level">Level <b>${level}</b></span>` : ""}</button>
      <div class="gm-sockets">${s.supports.slice(0, SOCKETS).map(socket).join("")}</div></li>`;
  },
  left() {
    const count = { str: 0, dex: 0, int: 0 }, st = stage().stats, keys = goal.data.get(hud.act())?.keys;
    for (const g of this.draft.flatMap(s => s.supports).map(x => x && bank.byName.get(x))) if (g?.support && attribute(g) in count) count[attribute(g)]++;
    const press = this.draft.filter(s => !bank.byName.get(s.name)?.tags?.includes("Persistent")).length;
    return `<h1 class="win-title">Skills</h1>${aims.choice()}<div class="win-body" data-keep="my-gems"><ul class="gm-list">${this.draft.map((s, i) => this.entry(s, i)).join("") || "<li>No gem yet. Add the first skill you use.</li>"}</ul>
      <div class="gm-more"><button class="gbtn" data-act="bench-new" aria-pressed="${this.target === "new"}">Add a skill</button><button class="gbtn" data-act="shot-open" aria-pressed="${shots.showing()}">Read a screenshot</button></div>
      <div class="gm-notes"><p>Supports: ${count.str} Strength, ${count.dex} Dexterity, ${count.int} Intelligence.</p>${keys && press > keys ? `<p class="down">${press} skills to press, for ${keys} keys: keep the first ${keys} on your bar.</p>` : ""}
        ${app.me.plan ? "" : aims.lacks({ Str: [st.Str, st.ReqStr], Dex: [st.Dex, st.ReqDex], Int: [st.Int, st.ReqInt] })}</div></div>`;
  },

  // What opens a socket after the first two
  orb(i) {
    const step = app.over.drops.supportSockets?.find(([, n]) => n === i + 1);
    return step && aims.ORBS[i + 1] ? ` This socket needs a ${aims.ORBS[i + 1]} Jeweller's Orb, which drops from level ${step[0]} areas.` : "";
  },

  // --- right: the chosen gem, and what it changes ---
  side() {
    const save = this.changed() ? `<div class="gm-do">${act("bench-keep", "Keep these gems", undefined, "gbtn on")}${act("bench-cancel", "Undo all", undefined, "gbtn")}</div>` : "";
    if (this.target === "new" || !this.draft.length) return `<div class="gm-text"><h2>Add a skill</h2><p>Pick one in the list. Its five sockets open here, ready to fill.</p>${save}</div>`;
    const s = this.draft[this.skill], on = s.supports[this.target], name = this.target === "skill" ? s.name : on, g = name && bank.byName.get(name);
    return `<header class="gm-title gm-${attribute(g)}">${name ? `<span class="${g?.support ? "gm-round on" : "gm-square"}">${gemPicture(name)}</span>` : `<span class="slot-ring"></span>`}<h2>${esc(name ?? "Empty socket")}</h2></header>
      <div class="gm-text">${g?.tags ? `<p class="gm-dim">${esc(g.tags)}</p>` : ""}${name ? `<p>${esc(g?.text ?? "")}</p>` : `<p>Pick a support, or drag one here.${this.orb(this.target)}</p>`}
      ${on && this.result?.now?.misfit?.includes(on) ? `<p class="down">This does nothing for ${esc(s.name)}.</p>` : ""}
      ${this.target === "skill" ? `<div class="gm-do"><label>Level <input type="number" min="1" max="40" id="bench-level" value="${s.level ?? ""}" placeholder="${this.result?.now?.level ?? "auto"}"></label>${act("bench-drop", "Remove this skill", undefined, "gbtn")}</div>`
        : on ? `<div class="gm-do">${act("bench-empty", "Take it out", undefined, "gbtn")}</div>` : ""}
      <div id="bench-numbers" class="gm-count" aria-live="polite">${this.numbers()}</div>${save || `<p class="gm-dim">${app.me.plan ? "These are the gems of this build." : "These are the gems you have now."}</p>`}</div>`;
  },

  numbers() {
    const r = this.result;
    if (!r) return "<p class=\"loading\">Calculating</p>";
    const line = (label, key, less) => {
      const a = r.before?.[key], b = r.now?.[key];
      if (b === undefined || !b && !a) return "";
      const moved = a !== undefined && Math.abs(a - b) >= .5;
      return `<div><dt>${label}</dt><dd><span data-count="${b}">${fmt(b)}</span>${moved ? ` <small class="${b > a !== !!less ? "up" : "down"}">was ${fmt(a)}</small>` : ""}</dd></div>`;
    };
    const rise = r.before?.dps ? r.now.dps / r.before.dps - 1 : 0;
    return `${r.now.dps || r.before?.dps ? `<p class="gm-power"><b data-count="${r.now.dps}">${fmt(r.now.dps)}</b> damage per second</p>` : `<p>Path of Building counts no damage for ${esc(this.draft[this.skill].name)} itself.</p>`}${gain(rise, "") ? `<p>${gain(rise, "on today")}</p>` : ""}
      ${this.parts(r.now)}<dl class="glist">${line("Hit pool", "ehp")}${line("Mana cost", "mana", true)}${line("Spirit left", "spirit")}</dl>`;
  },

  // Hits of a skill: the one that prepares the combo, and the one that pays. Every gain is counted on the chosen one
  parts(now) {
    if (!(now.parts?.length > 1)) return "";
    return `<div class="gm-parts" role="group" aria-label="Hit that counts">${now.parts.map(p => `<button class="gbtn" data-act="bench-part" data-v="${value(p.key)}" aria-pressed="${p.key === now.part}">
      ${esc(p.label)}<small>${p.hit >= 1 ? `${fmt(p.hit)} a hit` : `${fmt(p.dps)} per second`}</small></button>`).join("")}</div>
      <p class="gm-dim">All advice counts the hit you choose here.</p>`;
  },

  // Numbers roll from the old value to the new one
  counts: () => [...document.querySelectorAll("#bench-numbers [data-count]")].map(e => +e.dataset.count),
  roll(old) {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    document.querySelectorAll("#bench-numbers [data-count]").forEach((el, i) => {
      const to = +el.dataset.count, from = old[i], start = performance.now();
      if (from === undefined || Math.abs(from - to) < 1) return;
      const tick = t => {
        const k = Math.min(1, Math.max(0, t - start) / 450);
        el.textContent = fmt(from + (to - from) * (1 - (1 - k) ** 3));
        if (k < 1 && el.isConnected) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  },

  // --- middle: every gem that can go in the chosen place ---
  middle() {
    if (shots.showing()) return shots.gems();
    const s = this.draft[this.skill], skill = this.picksSkill(), meta = typeof this.target === "number" && bank.byName.get(s?.name)?.meta;
    const title = this.target === "new" ? "Every skill" : this.triggered ? `Skills for ${esc(s.name)} to use` : skill ? `Replace ${esc(s.name)}` : `Supports for ${esc(s.name)}`;
    return `<h1 class="win-title">${title}</h1><p class="win-sub" id="vault-hint"></p>
      <div class="gm-tabs" role="group" aria-label="Which gems">${[["str", "Strength"], ["dex", "Dexterity"], ["int", "Intelligence"]].map(([k, n]) => `<button class="gbtn gm-${k}" data-act="vault-cut" data-v='"${k}"' aria-pressed="${this.cut === k}"><i class="gm-dot"></i>${n}</button>`).join("")}
        ${skill ? ["Attack", "Spell", "Minion", "Persistent", "Totem", "Warcry", "Mark", "Meta"].map(t => `<button class="gbtn" data-act="vault-tag" data-v="${value(t)}" aria-pressed="${this.tag === t}">${t}</button>`).join("")
          : `<button class="gbtn" data-act="vault-lineage" aria-pressed="${!this.lineage}">Hide lineage gems</button>`}
        ${meta ? `<button class="gbtn" data-act="bench-triggered" data-v="${!this.triggered}" aria-pressed="${this.triggered}">Skills it can use</button>` : ""}</div>
      <div class="gm-rows" id="vault-list" data-keep="vault ${this.target === "new" ? "new" : `${this.skill} ${this.target}`}"></div>${aims.search("vault-find", this.words)}`;
  },

  found() {
    const words = this.words.toLowerCase().split(/\s+/).filter(Boolean), skill = this.picksSkill();
    const ranked = skill ? bank.gems.filter(g => !g.support && (!this.tag || (g.tags ?? "").includes(this.tag) || g.type === this.tag || this.tag === "Meta" && g.meta)).map(g => ({ g }))
      : (this.list ?? []).map(r => ({ ...r, g: bank.byName.get(r.name) })).filter(r => r.g && (this.lineage || !r.g.lineage));
    const text = g => `${g.name} ${g.tags} ${g.text}`.toLowerCase();
    const all = ranked.filter(({ g }) => (!this.cut || attribute(g) === this.cut) && words.every(w => text(g).includes(w)));
    const later = x => (x.g.from ?? 0) > app.me.level || skill && !x.g.tier;
    // What cannot drop yet comes last, still most useful first
    return all.sort((a, b) => later(a) - later(b) || (skill ? a.g.name.localeCompare(b.g.name) : 0));
  },

  tiles() {
    const list = $("vault-list");
    if (!list) return;
    const skill = this.picksSkill(), all = this.found(), shown = this.SHOWN + this.more, mine = this.draft[this.skill]?.supports ?? [], late = g => g.from > app.me.level ? `from level ${g.from}` : "";
    const tile = ({ g, dps, ehp, clash }) => {
      const worth = skill ? g.tier ? "" : "not from an uncut gem" : clash && clash !== g.name ? `replaces ${esc(clash)}` : gain(dps, "") || gain(ehp, "hit pool") || "no damage counted";
      return `<li><button class="gm-tile on gm-${attribute(g)}${g.lineage ? " lineage" : ""}" draggable="true" data-act="bench-put" data-v="${value(g.name)}" data-gem="${esc(g.name)}" data-hover aria-pressed="${!skill && mine.includes(g.name)}">
        <span class="${g.support ? "gm-round" : "gm-square"}">${gemPicture(g.name)}</span><b>${aims.name(g.name)}</b><small>${[worth, late(g)].filter(Boolean).join("<br>")}</small></button></li>`;
    };
    panels.write(list, all.length ? `<ul class="gm-tiles">${all.slice(0, shown).map(tile).join("")}</ul>${all.length > shown ? act("vault-more", `Show more (${all.length - shown} left)`, undefined, "gbtn gm-all") : ""}`
      : this.list || skill ? "<p>No gem matches.</p>" : "<p class=\"loading\">Trying every support on your skill</p>");
    list.scrollTop = panels.tops.get(list.dataset.keep) ?? 0;
    $("vault-hint").textContent = skill ? "Choose one, or search by name, tag or effect." : this.list ? `${this.list.length} supports work with it. The gain is compared with this socket empty.` : "";
  },

  draw() {
    if (!this.here()) return;
    panels.write($("gem-left"), this.left()); panels.write($("gem-tip"), this.side()); this.drawMiddle();
  },
  drawMiddle() { panels.write($("gem-mid"), this.middle()); this.tiles(); },

  // Only the last question counts: answers to older ones are dropped
  async ask() {
    const turn = ++this.turn, fresh = () => turn === this.turn && this.here() && this.who === app.me?.id, old = this.counts();
    this.draw();
    $("gem-mid").removeAttribute("aria-busy");
    if (this.target === "new" || !this.draft.length) return;
    const skills = this.clean(), index = this.skill, at = this.target;
    $("gem-mid").setAttribute("aria-busy", "true");
    try {
      const result = await send("bench", { skills, index });
      if (!fresh()) return;
      this.result = result;
      panels.write($("gem-left"), this.left()); panels.write($("gem-tip"), this.side());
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
      if ($("vault-list") && !this.list) $("vault-list").innerHTML = bad;
      say(e.message, true);
    } finally { if (fresh()) $("gem-mid").removeAttribute("aria-busy"); }
  },

  // Another skill or another socket
  aim(i, at) {
    if (i !== this.skill) this.list = this.result = null;
    if (typeof this.target !== typeof at) this.words = this.tag = "";
    this.skill = i; this.target = at; this.more = 0; this.triggered = false;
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
    const g = bank.byName.get(name), twin = this.draft.findIndex(s => s.name === name);
    if (at === "new" || !this.draft.length) {
      if (twin >= 0) { this.aim(twin, "skill"); say(`You already have ${name}.`); return this.ask(); }
      this.draft.push({ name, level: null, supports: this.five([]) });
      this.skill = this.draft.length - 1; this.target = 0; this.list = this.result = null; this.words = this.tag = "";
    } else if (at === "skill") {
      if (twin >= 0) return say(`You already have ${name}.`);
      const s = this.draft[this.skill];
      s.name = name; s.level = null; delete s.part;
      this.target = this.free(); this.list = this.result = null; this.words = this.tag = "";
    } else {
      const s = this.draft[this.skill].supports, same = s.findIndex((x, i) => x && i !== at && (x === name || g?.family && bank.byName.get(x)?.family === g.family));
      if (same >= 0) s[same] = null;
      s[at] = name;
      const next = s.indexOf(null);
      this.target = next >= 0 ? next : at; this.triggered = false;
    }
    this.more = 0;
    return this.ask();
  },
};

const aim = change => { change(); bench.more = 0; bench.triggered = false; return bench.ask(); };
actions["bench-at"] = ([i, at]) => {
  shots.open = false; bench.aim(i, at);
  const done = bench.ask();
  if (innerWidth <= 600) $("gem-tip").scrollIntoView({ block: "start" }); // one column: the words about the gem are further down
  return done;
};
actions["bench-new"] = () => aim(() => { shots.open = false; bench.target = "new"; bench.words = ""; });
actions["bench-part"] = key => { bench.draft[bench.skill].part = key; bench.list = null; return bench.ask(); };
actions["bench-put"] = name => bench.put(name);
actions["bench-empty"] = () => aim(() => { bench.draft[bench.skill].supports[bench.target] = null; });
actions["bench-drop"] = () => aim(() => { bench.draft.splice(bench.skill, 1); bench.skill = 0; bench.list = bench.result = null; bench.target = bench.draft.length ? bench.free() : "new"; });
actions["bench-triggered"] = on => { bench.triggered = on; bench.more = 0; return bench.ask(); };
actions["bench-cancel"] = () => { bench.reset(); return bench.ask(); };
actions["bench-keep"] = async () => { if (await change("skills", { skills: bench.clean() }, "Gems kept")) { bench.who = null; bench.open(); bench.ask(); } };
actions["vault-cut"] = cut => { bench.cut = bench.cut === cut ? "" : cut; bench.more = 0; bench.drawMiddle(); };
actions["vault-tag"] = tag => { bench.tag = bench.tag === tag ? "" : tag; bench.more = 0; bench.drawMiddle(); };
actions["vault-lineage"] = () => { bench.lineage = !bench.lineage; bench.more = 0; bench.drawMiddle(); };
actions["vault-more"] = () => { bench.more += 120; bench.tiles(); };
