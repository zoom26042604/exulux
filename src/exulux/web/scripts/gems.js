// The Skills page. "My gems" is in bench.js; here is "What to aim for": the gems of the build act by act, which the player
// takes one by one, ideas outside the build, and how to play.
const aims = {
  on: null, who: null, key: null, // on: the player chose the guide (true) or their gems (false)
  tab: "skill", skill: null, gem: null, // gem: the one described on the right, null for the skill itself
  words: "", kind: "support", writing: false,
  acts: new Map(), extras: new Map(), asking: null, // the build at every act, asked in the background

  ORBS: { 3: "Lesser", 4: "Greater", 5: "Perfect" },
  TABS: [["skill", "This skill"], ["build", "Whole build"], ["out", "Extra skills"], ["all", "All gems"], ["play", "How to play"]],
  FIGHTS: [["packs", "Packs", "Against a pack"], ["rares", "Rares", "Against a rare monster"], ["bosses", "Bosses", "Against a boss"], ["danger", "Danger", "When it goes wrong"]],
  HUES: { str: "Strength", dex: "Dexterity", int: "Intelligence" },

  aiming() { return !!goal.follows() && (this.on ?? !!app.me.plan); },
  choice() {
    const label = app.me.plan ? ["Change the build", "Act by act"] : ["My gems", "What to aim for"];
    return goal.follows() ? `<div class="gm-choice" role="group" aria-label="Which gems">${[false, true].map((v, i) => `<button class="gbtn" data-act="gems-aim" data-v="${v}" aria-pressed="${v === this.aiming()}">${label[i]}</button>`).join("")}</div>` : "";
  },
  search: (id, words) => `<div class="well gsearch gm-search"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><circle cx="12" cy="8" r="5.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8 12 2 18" stroke="currentColor" stroke-width="3"/></svg>
    <input id="${id}" type="search" placeholder="Name, tag or effect" aria-label="Find a gem by name, tag or effect" value="${esc(words)}" autocomplete="off"><button data-act="gems-clear" data-v="${value(id)}" aria-label="Clear the search">✕</button></div>`,
  name: n => esc(n).replace(/ ([IVX]+)$/, "&nbsp;$1"), // the level of a support stays on the line of its last word
  label: act => act ? `act ${act}` : "the complete build",
  lacks(needs) {
    const list = [["Str", "Strength"], ["Dex", "Dexterity"], ["Int", "Intelligence"]].map(([k, n]) => [n, (needs[k]?.[1] ?? 0) - (needs[k]?.[0] ?? 0)]).filter(([, n]) => n > 0);
    return list.length ? `<p class="down">You will need ${list.map(([n, x]) => `${fmt(x)} more ${n}`).join(" and ")} for all of these. Look for it on a ring or an amulet, or leave the last gem for later.</p>` : "";
  },

  // --- what the character has ---
  mine: name => app.me.skills.find(s => s.name === name),
  has(skill, support) { const m = this.mine(skill); return !!app.me.plan || !!m && (!support || m.supports.includes(support)); },
  give(list, skill, support) {
    const mine = list.find(s => s.name === skill);
    if (!support) { if (!mine) list.push({ name: skill, level: null, supports: [] }); return; }
    if (!mine || mine.supports.includes(support)) return;
    const wanted = goal.data.get(goal.act)?.skills.find(s => s.name === skill)?.supports ?? [], family = bank.byName.get(support)?.family;
    // It takes the place of a lesser version of itself or, once the sockets are full, of a support the build does not use
    let out = family ? mine.supports.find(x => bank.byName.get(x)?.family === family) : undefined;
    if (!out && mine.supports.length >= wanted.length) out = mine.supports.find(x => !wanted.includes(x));
    mine.supports = [...mine.supports.filter(x => x !== out), support];
    return out;
  },
  remove(list, skill, support) {
    const i = list.findIndex(s => s.name === skill);
    if (i < 0) return;
    if (support) list[i].supports = list[i].supports.filter(x => x !== support); else list.splice(i, 1);
  },
  // Saves the change, and makes it in the gems being tried too
  fill(skill, how, done) {
    const list = app.me.skills.map(s => ({ ...s, supports: [...s.supports] })), out = how(list);
    bench.follow = { skill, how };
    return change("skills", { skills: list }, `${done}${out ? `, in the place of ${out}` : ""}`).finally(() => { bench.follow = null; });
  },
  take(skill, support) {
    const on = this.has(skill, support), label = on ? "Take out" : "I have it";
    return `<button class="gbtn gm-have" data-act="${on ? "drop-gem" : "have-gem"}" data-v="${value({ skill, support })}" aria-label="${label}: ${esc(support ?? skill)}">${label}</button>`;
  },

  // --- left: the skills of the act ---
  sockets: (g, i) => !g.limits ? 5 : i ? g.limits.others : g.limits.sockets, // only the first skill is promised the extra socket
  entry(g, s, i) {
    const on = s.name === this.skill, have = this.has(s.name), left = s.supports.filter(x => !this.has(s.name, x)).length, plan = app.me.plan;
    const free = Math.max(this.sockets(g, i), s.supports.length), more = plan ? [] : (this.mine(s.name)?.supports ?? []).filter(x => !s.supports.includes(x));
    const state = plan ? "" : !have ? "to get" : left ? `${plural(left, "support")} to add` : "ready";
    const notes = [state, s.from > 1 && !have ? `from level ${s.from}` : "", s.key ? "" : "no key needed"].filter(Boolean).join(", ");
    const socket = k => {
      const x = s.supports[k], level = app.over.drops.supportSockets?.find(([, n]) => n === k + 1)?.[0];
      if (x) return `<button class="slot-ring has gm-${attribute(bank.byName.get(x))} ${this.has(s.name, x) ? "" : "miss"}" data-act="gems-show" data-v="${value([s.name, x])}" data-gem="${esc(x)}" data-hover aria-pressed="${on && this.gem === x}" aria-label="${esc(x)}${this.has(s.name, x) ? "" : ", to get"}">${gemPicture(x)}</button>`;
      if (k < free) return `<button class="slot-ring" data-act="gems-free" data-v="${value(s.name)}" aria-label="Free socket of ${esc(s.name)}: look for a support" title="Free socket"></button>`;
      return `<span class="slot-ring lock" title="Needs a ${this.ORBS[k + 1]} Jeweller's Orb, from level ${level} areas"><small>${level}</small></span>`;
    };
    return `<li class="gm-entry ${on ? "on" : ""}"><div class="gm-line"><button class="gm-head ${have ? "" : "miss"}" data-act="gems-show" data-v="${value([s.name])}" aria-pressed="${on && !this.gem}"><span class="gm-square">${gemPicture(s.name)}</span>
        <span class="gm-name"><b>${esc(s.name)}</b><small class="${state === "ready" ? "up" : ""}">${notes}</small></span></button>${plan || have && !on ? "" : this.take(s.name)}</div>
      <div class="gm-sockets">${[0, 1, 2, 3, 4].map(socket).join("")}</div>
      ${on && !plan && have && (s.supports.length || more.length) ? `<ul class="to-get">${[...s.supports, ...more].map(x => `<li><span class="gm-small">${gemPicture(x)}</span><span>${esc(x)}</span>${this.take(s.name, x)}</li>`).join("")}</ul>` : ""}</li>`;
  },
  left(g) {
    const l = g.limits, plan = app.me.plan, orb = l && this.ORBS[l.sockets], at = l && app.over.drops.supportSockets?.find(([, n]) => n === l.sockets)?.[0], press = g.skills.filter(s => s.key).length;
    const all = g.skills.every(s => this.has(s.name) && s.supports.every(x => this.has(s.name, x))), q = g.quality, quality = Math.round((q?.gain ?? 0) * 100);
    return `<h1 class="win-title">Skills</h1>${this.choice()}<div class="win-body" id="goal-gems" data-keep="aims ${g.act}">
      ${plan ? "" : "<p class=\"gm-lead\">Say what you have here, and it goes on your character.</p>"}<ul class="gm-list">${g.skills.map((s, i) => this.entry(g, s, i)).join("") || "<li>No gem yet in this act.</li>"}</ul>
      ${plan || all ? "" : `<button class="gbtn gm-all" data-act="goal-gems">I have all of these</button><p class="gm-lead">This replaces the gems of your character.</p>`}
      <div class="gm-notes">${g.keys && press > g.keys ? `<p class="down">${press} skills to press, for ${g.keys} keys: keep the first ${g.keys} on your bar.</p>` : ""}${this.lacks(g.needs)}
        ${l ? `<h2 class="ghead">Sockets</h2><p>Supports go up to level ${l.tier} in this act. ${orb ? `${l.others < l.sockets ? "Your main skill" : "Each skill"} can have ${l.sockets} of them with a ${orb} Jeweller's Orb, which drops from level ${at} areas.${l.others < l.sockets ? ` Count on ${l.others} for the others.` : ""}` : `Every skill has ${l.sockets} support sockets, and nothing adds a third one yet.`}</p>` : ""}
        ${g.gemLevel ? `<h2 class="ghead">Levels</h2><p>Skill gems go up to level ${g.gemLevel.level}${g.act ? " in this act" : ""}: an Uncut Skill Gem of level ${g.gemLevel.level} ${g.gemLevel.from ? `drops from level ${g.gemLevel.from} areas` : "comes from maps"}. Use it on your main skill first.</p>` : ""}
        ${quality >= 1 ? `<p>20% quality on ${esc(q.skill)} adds ${quality}% damage. Each Gemcutter's Prism gives it quality.</p>` : ""}</div></div>`;
  },

  // --- middle: five ways to look at the gems ---
  tile(name, { on = true, small = "", mark = "" } = {}) {
    const g = bank.byName.get(name), chosen = name === (this.gem ?? this.skill);
    return `<li><button class="gm-tile gm-${attribute(g)} ${on ? "on" : ""}" data-act="gems-look" data-v="${value(name)}" data-gem="${esc(name)}" data-hover aria-pressed="${chosen}">
      <span class="${g?.support ? "gm-round" : "gm-square"}">${gemPicture(name)}</span><b>${this.name(name)}</b>${small ? `<small>${small}</small>` : ""}${mark ? `<i>${mark}</i>` : ""}</button></li>`;
  },
  row: (tag, body, cls = "") => `<section class="gm-row ${cls}"><h2 class="tag">${tag}</h2>${body}</section>`,
  tiles: list => `<ul class="gm-tiles">${list.join("")}</ul>`,
  // Every act of the build in order, the complete build last. An act not read yet has no skills
  road() { return [...app.over.acts.map(a => a.act), 0].map(act => ({ act, skills: this.acts.get(act)?.skills })); },
  when(act) { const n = a => a || 99; return act === goal.act ? "now" : n(act) > n(goal.act) ? "later" : ""; },
  ROWS: {
    skill(g) {
      let old, seen = false;
      return this.road().map(({ act, skills }) => {
        const when = this.when(act), say = t => this.row(act || "Final", `<p>${t}</p>`, `${when} flat`);
        if (!skills) return say("<span class=\"loading\">Reading this act</span>");
        const s = skills.find(x => x.name === this.skill), before = old;
        old = s;
        if (!s) return say(seen ? "The build no longer uses it" : "Not in the build yet");
        seen = true;
        if (!s.supports.length) return say("No support");
        if (before && when !== "now" && String([...before.supports].sort()) === String([...s.supports].sort())) return say("Same supports as before");
        const gone = before?.supports.filter(x => !s.supports.includes(x)) ?? [];
        return this.row(act || "Final", this.tiles(s.supports.map(x => this.tile(x, { on: when !== "later" && this.has(s.name, x), mark: before && !before.supports.includes(x) ? "new" : "" })))
          + (gone.length ? `<p>Take out ${gone.map(esc).join(" and ")}</p>` : ""), when);
      }).join("");
    },
    build(g) {
      const road = this.road(), seen = new Set();
      return road.map(({ act, skills }, i) => {
        const when = this.when(act);
        if (!skills) return this.row(act || "Final", "<p class=\"loading\">Reading this act</p>", `${when} flat`);
        const fresh = skills.filter(s => !seen.has(s.name));
        fresh.forEach(s => seen.add(s.name));
        if (!fresh.length) return this.row(act || "Final", "<p>No new skill</p>", `${when} flat`);
        return this.row(act || "Final", this.tiles(fresh.map(s => {
          const last = road.findLastIndex(r => r.skills?.some(x => x.name === s.name));
          return this.tile(s.name, { on: this.has(s.name), small: s.from > 1 ? `from level ${s.from}` : "", mark: last < road.length - 1 && last >= i && road.every(r => r.skills) ? `until ${road[last].act}` : "" });
        })), when);
      }).join("");
    },
    out() {
      const e = this.extras.get(goal.act);
      if (!e) return "<p class=\"loading\">Looking for ideas</p>";
      if (!e.extras.length) return "<p class=\"gm-lead\">Nothing to suggest for this act.</p>";
      return `<p class="gm-lead">Ideas to try. The build works without them, and its numbers do not count them.</p><div id="extras">${[["speed", "Speed"], ["bosses", "Bosses"], ["safety", "Safety"]].map(([k, label]) => {
        const list = e.extras.filter(x => x.for === k);
        return list.length ? this.row(label, this.tiles(list.map(x => this.tile(x.skill, { small: x.swap ? `${esc(x.weapon)}, weapon set II` : x.level > 1 ? `from level ${x.level}` : "" }))), "wide") : "";
      }).join("")}</div>`;
    },
    all(g) {
      const words = this.words.toLowerCase().split(/\s+/).filter(Boolean), used = new Set(g.skills.flatMap(s => [s.name, ...s.supports]));
      const found = bank.gems.filter(x => !!x.support === (this.kind === "support") && words.every(w => `${x.name} ${x.tags} ${x.text}`.toLowerCase().includes(w))).sort((a, b) => used.has(b.name) - used.has(a.name) || a.name.localeCompare(b.name));
      return `<div class="gm-tabs" role="group" aria-label="Kind of gem">${[["support", "Support gems"], ["skill", "Skill gems"]].map(([k, n]) => `<button class="gbtn" data-act="gems-kind" data-v="${value(k)}" aria-pressed="${this.kind === k}">${n}</button>`).join("")}</div>
        <p class="gm-lead">In colour: used in ${this.label(goal.act)}.${found.length > 180 ? " Search to see more." : ""}</p>${found.length ? this.tiles(found.slice(0, 180).map(x => this.tile(x.name, { on: used.has(x.name) }))) : "<p>No gem matches.</p>"}`;
    },
    play(g) {
      if (this.writing) return `<form data-form="play" class="gm-write"><p class="gm-lead">One step per line, in the order you press them. Start a line with the name of a skill and a colon, as in <q>${esc(g.named[0] ?? "Skill")}: when the monster glows</q>: the acts without that skill leave the line out.</p>
        ${this.FIGHTS.map(([k, , label]) => `<label>${label}<textarea name="${k}" rows="5" maxlength="4000">${esc(g.play[k] ?? "")}</textarea></label>`).join("")}<div class="gm-do"><button class="gbtn on">Save how to play</button>${act("play-cancel", "Cancel", undefined, "gbtn")}</div></form>`;
      const rows = this.FIGHTS.map(([k, label]) => [label, this.steps(g, g.play[k] ?? "")]).filter(([, s]) => s).map(([label, s]) => this.row(label, `<ol class="gm-steps">${s}</ol>`, "wide")).join("");
      return `${rows || `<p class="gm-lead">${app.me.plan ? "Say which skill to press, in which order, against packs, rare monsters and bosses. Every act shows the steps of its own skills." : "Nobody wrote how to play this build yet."}</p>`}${app.me.plan ? act("play-edit", rows ? "Change how to play" : "Write how to play", undefined, "gbtn gm-all") : ""}`;
    },
  },
  // A step that starts with "Skill name:" only shows in the acts that have that skill, so one text follows the build to the end
  split(g, line) { const m = line.match(/^([^:]{2,60}):\s*(.+)$/); return m && g.named.includes(m[1].trim()) ? [m[1].trim(), m[2][0].toUpperCase() + m[2].slice(1)] : [null, line]; },
  lines: text => text.split("\n").map(l => l.trim()).filter(Boolean),
  steps(g, text) {
    const now = new Set(g.skills.map(s => s.name));
    return this.lines(text).map(line => {
      const [skill, words] = this.split(g, line);
      if (skill && !now.has(skill)) return "";
      return skill ? `<li><button class="gm-square" data-act="gems-look" data-v="${value(skill)}" data-gem="${esc(skill)}" data-hover aria-label="${esc(skill)}">${gemPicture(skill)}</button><p><b>${esc(skill)}</b> ${esc(words)}</p></li>` : `<li><span></span><p>${esc(line)}</p></li>`;
    }).join("");
  },
  middle(g) {
    const under = { skill: `Support gems for ${esc(this.skill ?? "")}`, build: "Skill gems, by the act they arrive in", out: "Skills outside the build", all: "Every gem of the game", play: `What to press in ${this.label(goal.act)}` }[this.tab];
    return `<h1 class="win-title">Gemcutting</h1><p class="win-sub">${under}</p>
      <div class="gm-tabs" role="group" aria-label="Gems to show">${this.TABS.map(([k, n]) => `<button class="gbtn" data-act="gems-tab" data-v="${value(k)}" aria-pressed="${this.tab === k}">${n}</button>`).join("")}</div>
      <div class="gm-rows" id="gem-rows" data-keep="rows ${this.tab} ${this.tab === "skill" ? this.skill : ""} ${goal.act}">${this.ROWS[this.tab].call(this, g)}</div>${this.search("gems-find", this.words)}`;
  },

  // --- right: the gem being looked at ---
  side(g) {
    const name = this.gem ?? this.skill, d = bank.byName.get(name), extra = this.extras.get(goal.act)?.extras.find(x => x.skill === name), road = this.road().filter(r => r.skills);
    if (!name) return "<div class=\"gm-text\"><h2>No gem yet</h2><p>This act has no skill gem.</p></div>";
    const wanted = g.skills.find(s => s.name === this.skill), here = name === this.skill || wanted?.supports.includes(name) || this.mine(this.skill)?.supports.includes(name);
    const acts = list => { const n = list.filter(Boolean), end = list.includes(0) ? "the complete build" : ""; return [n.length > 1 ? `acts ${n[0]} to ${n.at(-1)}` : n.length ? `act ${n[0]}` : "", end].filter(Boolean).join(" and "); };
    const inActs = road.filter(r => r.skills.some(s => s.name === name)).map(r => r.act), from = road.flatMap(r => r.skills).find(s => s.name === name)?.from;
    const users = [...new Set(road.flatMap(r => r.skills.filter(s => s.supports.includes(name)).map(s => s.name)))].map(u => `${esc(u)} (${acts(road.filter(r => r.skills.some(s => s.name === u && s.supports.includes(name))).map(r => r.act))})`);
    const facts = [[d?.support ? "Support" : "Skill", this.HUES[attribute(d)]], from > 1 && ["From level", from], inActs.length && ["In the build", acts(inActs)]].filter(x => x && x[1]);
    const press = d?.support ? [] : this.FIGHTS.flatMap(([k, , label]) => this.lines(g.play[k] ?? "").map(l => this.split(g, l)).filter(([skill]) => skill === name).map(([, words]) => [label, words]));
    const own = app.me.plan || !here ? "" : name === this.skill ? this.take(name) : this.has(this.skill) ? this.take(this.skill, name) : `<p class="gm-dim">Get ${esc(this.skill)} first.</p>`;
    return `<header class="gm-title gm-${attribute(d)}"><span class="${d?.support ? "gm-round on" : "gm-square"}">${gemPicture(name)}</span><h2>${esc(name)}</h2></header><div class="gm-text">
      ${d?.tags ? `<p class="gm-dim">${esc(d.tags)}</p>` : ""}<dl class="gm-facts">${facts.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join("")}</dl><p>${esc(d?.text ?? "Path of Building has no description for this gem.")}</p>
      ${users.length ? `<p class="gm-dim">Supports ${users.join(", ")}.</p>` : ""}
      <div class="gm-do">${own}${here ? act("gems-try", d?.support ? "Try without it" : "Try another level", { gem: name, how: d?.support ? "without" : "level" }, "gbtn")
        : act("gems-try", d?.support ? `Try it in ${esc(this.skill)}` : "Try this skill", { gem: name, how: "with" }, "gbtn")}</div>
      ${extra ? this.extra(extra, this.extras.get(goal.act)) : ""}${press.length ? `<h3>When to press it</h3><dl class="gm-when">${press.map(([w, t]) => `<div><dt>${w}</dt><dd>${esc(t)}</dd></div>`).join("")}</dl>` : ""}</div>`;
  },
  extra(x, e) {
    const more = [["Str", "Strength"], ["Dex", "Dexterity"], ["Int", "Intelligence"]].filter(([k]) => x.lacks[k]).map(([k, n]) => `${x.lacks[k]} more ${n}`);
    const notes = [
      x.swap ? `Put ${x.weapon === "Shield" ? "any one-handed weapon and a Shield" : `any ${x.weapon}`} in your second weapon set, and tick only Weapon Set II for this skill in the skill panel: the game swaps by itself.` : "",
      x.holds.length ? `It takes the place of the ${x.holds.join(" and ")} the build has there.` : "",
      x.swap && e.spirit.length ? "The Spirit of your main weapon does not count while you hold the other set." : "",
      x.spirit ? `Reserves ${x.spirit} Spirit, which this build has left.` : "",
      x.key && e.keys[1] && e.keys[0] >= e.keys[1] ? `Your ${e.keys[1]} keys are all used: it takes the place of another skill.` : "",
      more.length ? `You need ${more.join(" and ")}.` : ""].filter(Boolean);
    return `<h3>Why</h3><p>${x.dps ? `${goal.gains({ dps: x.dps })}. ` : ""}${esc(x.why)}</p><h3>How</h3><p>${esc(x.how)}</p>${notes.map(n => `<p class="gm-dim">${esc(n)}</p>`).join("")}`;
  },

  // --- drawing ---
  open() {
    goal.reset();
    const key = `${goal.who} ${app.me.plan ? JSON.stringify(app.me.skills) : ""}`;
    if (this.who !== app.me.id) Object.assign(this, { who: app.me.id, on: null, tab: "skill", skill: null, gem: null, words: "", writing: false });
    if (this.key !== key) { this.key = key; this.acts.clear(); this.extras.clear(); }
  },
  here: () => $("gem-left") && aims.aiming(),
  draw() {
    const g = goal.data.get(goal.act);
    if (!g || !this.here()) return;
    if (!g.skills.some(s => s.name === this.skill)) { this.skill = g.skills[0]?.name ?? null; this.gem = null; }
    panels.write($("gem-left"), this.left(g)); panels.write($("gem-mid"), this.middle(g)); panels.write($("gem-tip"), this.side(g));
  },
  async show() {
    if (!this.here()) return;
    $("gem-mid").removeAttribute("aria-busy"); // left by a question about the character's own gems
    goal.act ??= goal.mine();
    if (!goal.data.has(goal.act)) {
      panels.write($("gem-left"), `<h1 class="win-title">Skills</h1>${this.choice()}<p class="loading">Reading the gems of this act</p>`);
      $("gem-mid").innerHTML = $("gem-tip").innerHTML = "";
    }
    try {
      const g = goal.data.get(goal.act) ?? await goal.load();
      if (!g || !this.here()) return;
      this.acts.set(goal.act, g);
      this.draw();
      this.rest();
    } catch (e) { if (this.here()) $("gem-left").innerHTML = `<h1 class="win-title">Skills</h1>${this.choice()}<p class="down">${esc(e.message)}</p>`; }
  },
  // The ideas of this act, then the acts not read yet. The page shows each one when it arrives
  async rest() {
    const key = this.key, id = app.me.id, asking = this.asking = {}, on = () => asking === this.asking && key === this.key && this.here();
    const ask = async (map, act, what) => {
      if (map.has(act)) return;
      const found = await request(`${what}?id=${id}&act=${act}`);
      if (key !== this.key) return;
      Object.assign(B.gems, found.gems); map.set(act, found);
      if (on()) this.draw();
    };
    try {
      await ask(this.extras, goal.act, "extras");
      for (const act of [...app.over.acts.map(a => a.act), 0]) { if (!on()) return; await ask(this.acts, act, "goal"); }
    } catch (e) { if (on()) say(e.message, true); }
  },
};

views.gems = {
  wide: true,
  html: () => `<section class="win gm-skills" id="gem-left" aria-label="Skills"><h1 class="win-title">Skills</h1><p class="loading">Reading every gem of the game</p></section>
    <section class="win middle gm-cut" id="gem-mid" aria-label="Gems to choose"></section><section class="win gm-tip" id="gem-tip" aria-label="The chosen gem"></section>`,
  async show() {
    if (!bank.byName) {
      try { await bank.load(); } catch (e) { if ($("gem-left")) $("gem-left").innerHTML = `<h1 class="win-title">Skills</h1><p class="down">${esc(e.message)}</p>`; return; }
    }
    if (!$("gem-left")) return;
    aims.open();
    if (bench.asked) aims.on = !app.me.skills.some(s => s.name === bench.asked); // not on the character yet: the build has it
    if (bench.asked && aims.on) { aims.skill = bench.asked; aims.gem = null; }
    bench.open();
    return aims.aiming() ? aims.show() : bench.ask();
  },
  start() {
    const root = $("main");
    root.addEventListener("input", e => {
      if (e.target.id === "vault-find") { bench.words = e.target.value; bench.more = 0; bench.tiles(); }
      if (e.target.id !== "gems-find") return;
      aims.words = e.target.value;
      if (aims.tab === "all") return void ($("gem-rows").innerHTML = aims.ROWS.all.call(aims, goal.data.get(goal.act)));
      aims.tab = "all"; aims.draw();
      $("gems-find").setSelectionRange(aims.words.length, aims.words.length);
    });
    root.addEventListener("change", e => {
      if (e.target.id !== "bench-level") return;
      const n = Math.round(+e.target.value);
      bench.draft[bench.skill].level = n >= 1 && n <= 40 ? n : null;
      bench.ask();
    });

    // Drag a gem of the list into a socket or onto a skill, a socket onto another, or a socket back to the list
    let held = null;
    const place = text => text.split(",").map(Number);
    const over = e => {
      const el = e.target.closest?.("[data-drop],[data-drop-skill],#gem-mid");
      if (!held || !el) return null;
      if (el.dataset.drop) return held.from || held.support || bank.byName.get(bench.draft[place(el.dataset.drop)[0]].name)?.meta ? el : null;
      return el.dataset.dropSkill ? held.from ? null : el : held.from ? el : null;
    };
    const clear = keep => root.querySelectorAll(".aimed").forEach(x => x !== keep && x.classList.remove("aimed"));
    root.addEventListener("dragstart", e => {
      const el = e.target.closest?.("[draggable='true']");
      if (!el) return;
      held = el.dataset.from ? { from: place(el.dataset.from) } : { name: el.dataset.gem, support: !!bank.byName.get(el.dataset.gem)?.support };
      e.dataTransfer.setData("text/plain", el.dataset.gem ?? ""); e.dataTransfer.effectAllowed = "move";
      const picture = el.querySelector(".gem-art");
      if (picture) e.dataTransfer.setDragImage(picture, picture.clientWidth / 2, picture.clientHeight / 2);
      details.hide(true);
    });
    root.addEventListener("dragover", e => { const el = over(e); clear(el); if (el) { e.preventDefault(); el.classList.add("aimed"); } });
    root.addEventListener("dragend", () => { held = null; clear(); });
    root.addEventListener("drop", e => {
      const el = over(e), what = held;
      held = null; clear();
      if (!el) return;
      e.preventDefault();
      if (what.from) {
        const [i, k] = what.from, a = bench.draft[i].supports, [j, m] = el.dataset.drop ? place(el.dataset.drop) : [i, k], b = bench.draft[j].supports;
        if (el.dataset.drop) [a[k], b[m]] = [b[m], a[k]]; else a[k] = null;
        bench.aim(j, m); bench.list = bench.result = null;
        return bench.ask();
      }
      const [i, k] = el.dataset.drop ? place(el.dataset.drop) : [+el.dataset.dropSkill];
      bench.aim(i, "skill");
      bench.put(what.name, k ?? (what.support ? bench.free() : "skill"));
    });
  },
};

const glance = change => { change(); aims.draw(); if (innerWidth <= 600) $("gem-tip").scrollIntoView({ block: "start" }); };
actions["gems-aim"] = on => { aims.on = on; return views.gems.show(); };
actions["gems-tab"] = tab => { aims.tab = tab; aims.writing = false; aims.draw(); };
actions["gems-kind"] = kind => { aims.kind = kind; aims.draw(); };
actions["gems-show"] = ([skill, gem = null]) => glance(() => { aims.skill = skill; aims.gem = gem; });
actions["gems-look"] = name => glance(() => { if (goal.data.get(goal.act).skills.some(s => s.name === name)) { aims.skill = name; aims.gem = null; } else aims.gem = name; });
actions["gems-free"] = skill => { Object.assign(aims, { skill, gem: null, tab: "all", kind: "support" }); aims.draw(); $("gems-find").focus(); };
actions["gems-clear"] = id => { if (id === "vault-find") { bench.words = ""; bench.drawMiddle(); } else { aims.words = ""; aims.draw(); } $(id).focus(); };
// From the guide to the character's own gems, with the change already made there, but not saved
actions["gems-try"] = ({ gem, how }) => {
  aims.on = false; shots.open = false;
  const support = !!bank.byName.get(gem)?.support, name = support ? aims.skill : gem;
  let i = bench.draft.findIndex(s => s.name === name);
  if (i < 0) i = bench.draft.push({ name, level: null, supports: bench.five([]) }) - 1;
  const s = bench.draft[i].supports, at = s.indexOf(gem);
  bench.aim(i, "skill"); bench.list = bench.result = null;
  if (support && how === "without" && at >= 0) { s[at] = null; bench.target = at; }
  if (support && how === "with" && at < 0) return bench.put(gem, s.includes(null) ? s.indexOf(null) : s.length - 1);
  const done = bench.ask();
  if (how === "level") $("bench-level")?.focus();
  return done;
};
actions["play-edit"] = () => { aims.writing = true; aims.draw(); document.querySelector(".gm-write textarea").focus(); };
actions["play-cancel"] = () => { aims.writing = false; aims.draw(); };
actions.play = async (v, form) => {
  const d = new FormData(form);
  try {
    await send("play", { play: Object.fromEntries(aims.FIGHTS.map(([k]) => [k, d.get(k) ?? ""])) });
    goal.data.clear(); aims.acts.clear(); aims.writing = false;
    await aims.show();
    say("Saved how to play");
  } catch (e) { say(e.message, true); }
};
actions["have-gem"] = ({ skill, support }) => { aims.skill = skill; return aims.fill(skill, list => aims.give(list, skill, support), `You have ${support ?? skill}`); };
actions["drop-gem"] = ({ skill, support }) => aims.fill(skill, list => aims.remove(list, skill, support), `${support ?? skill} taken out`);
actions["goal-gems"] = () => change("skills", { skills: goal.data.get(goal.act).skills }, "These gems are now on your character");
