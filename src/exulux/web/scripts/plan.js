// "Passives": the tree, what to take and in which order, the choices of the campaign, the jewels, and the passive you open.
const plan = {
  who: null, route: null, road: null, jewelsFor: null, // jewelsFor: the jewels its empty sockets want. route: best next passives of the character. road: the build, act by act
  drawn: null, folded: false, words: "", peek: null, pin: null, asked: null, // asked: a passive another page wants to show
  FOCUS: { damage: "mostly damage", balanced: "damage and survival equally", survival: "mostly survival" },

  act: () => goal.act ?? goal.mine(),
  // The act the character plays, or no build to follow: the order comes from what the character has
  live() { return !app.me.plan && (!goal.follows() || this.act() === goal.mine()); },
  has: id => state.alloc.has(id),
  got(id) { return !app.me.plan && this.has(id); },
  editable() { return !app.me.plan || !this.act(); },
  ascendancy: () => stage().ascendancy ?? plan.peek ?? app.me.target?.ascendancy ?? app.me.ascendancies[0]?.[1] ?? null,

  // --- Steps, the same shape for the route and for the build ---
  steps(list) {
    return list.map(s => ({ ...s, ids: s.path.map(n => n.id ?? n), names: s.path.map(n => n.attribute ? this.route.attribute : n.name ?? T.nodes[n]?.[3]) }));
  },
  past() { const act = this.act(); return (this.road?.acts ?? []).filter(a => a.build && (!act || a.act < act)); },
  current() { const act = this.act(); return this.road?.acts.find(a => a.act === act)?.build; },

  row: (id, picture, name, note, more = "") => `<button class="ps-row" data-act="ps-open" data-v="${id}" aria-pressed="${plan.pin === id}">${more}${picture}<span><b>${name}</b><small>${note}</small></span></button>`,
  picture: file => file ? `<img src="${icon(file)}" alt="" width="64" height="64">` : "<i></i>",
  list(steps, from = 1) {
    return `<ol>${steps.map((s, i) => {
      const got = s.ids.every(n => this.got(n)), left = app.me.plan ? s.ids.length : s.ids.filter(n => !this.has(n)).length, names = new Map();
      for (const n of s.names.slice(0, -1)) names.set(n, (names.get(n) ?? 0) + 1);
      const through = [...names].map(([n, k]) => k > 1 ? `${k} ${n}` : n).join(", ");
      const note = `${got ? "taken" : plural(left, "point")}${through ? `, through ${esc(through)}` : ""}`;
      return `<li class="${got ? "got" : ""}" data-ids="${value(s.ids)}">${this.row(s.id, this.picture(s.icon), esc(s.name), note, `<i class="tag">${from + i}</i>`)}${s.dps == null ? "" : effect(s.dps, s.ehp)}</li>`;
    }).join("")}</ol>`;
  },

  // What the free points pay for, then the rest
  next() {
    const all = this.steps(this.route.route), free = Math.max(0, app.me.points.free), now = [], sids = list => list.flatMap(s => s.path.map(n => n.sid));
    let spent = 0;
    for (const s of all) { if (spent + s.ids.length > free) break; spent += s.ids.length; now.push(s); }
    const then = all.slice(now.length), name = app.me.target?.name;
    if (!all.length) return name ? `<p>You have every passive of ${esc(name)}. Choose what comes next on the <a href="#builds">Builds page</a>.</p>` : "<p>No passive near you brings damage or survival that Path of Building can measure.</p>";
    const debt = app.me.points.free < 0 ? `You have spent ${plural(-app.me.points.free, "point")} more than your level and rewards give. Check your level and the Campaign page.` : "You have no free point. The next level gives one.";
    return `<h3 class="ghead">Take now</h3>${now.length ? `<p>${spent === free ? `This spends your ${plural(free, "free point")}.` : `This spends ${spent} of your ${plural(free, "free point")}.`}</p>${this.list(now)}
        ${act("take", now.length > 1 ? "Take them all" : `Take ${esc(now[0].name)}`, { nodes: sids(now) }, "gbtn on")}`
      : free ? `<p>You have ${plural(free, "free point")} and the first step needs ${then[0].ids.length}.</p>${act("take", "Start its path", { nodes: sids(then).slice(0, free) }, "gbtn on")}` : `<p>${debt}</p>`}
      ${then.length ? `<h3 class="ghead">Then</h3>${this.list(then, now.length + 1)}` : ""}
      <p class="ps-note">Most gain per point first, for ${this.FOCUS[app.me.focus]}. <a href="#settings">Change</a></p>`;
  },

  // --- Rewards of the campaign that ask for a choice ---
  asks: () => app.me.rewards.filter(r => r.options && r.node),
  gift: id => app.me.rewards.find(r => r.node === id),
  choices() {
    return this.asks().map(r => {
      const mine = app.me.quests[r.id], build = this.road?.quests?.[r.id], chosen = mine ?? build;
      const text = chosen === undefined ? "Choose one" : r.options[chosen].join(", ");
      const note = `Act ${r.act}, ${esc(r.who)}${mine === undefined && chosen !== undefined ? ", what the build takes" : ""}`;
      return `<li>${this.row(r.node, `<i class="tag ps-number">${chosen === undefined ? "?" : r.order[chosen] + 1}</i>`, esc(text), note)}</li>`;
    }).join("");
  },

  // --- Jewels ---
  jewel(id) {
    const find = g => g?.stage.items.find(i => i.slot === `Jewel ${id}`), worn = find({ stage: stage() });
    if (worn) return { item: worn, worn: true };
    const item = find(goal.data.get(plan.act())) ?? find(goal.data.get(0));
    if (item) return { item, worn: false };
    const want = [...this.jewelsFor?.sockets ?? [], ...this.jewelsFor?.near ?? []].find(j => j.node === id);
    return want && { item: { rarity: "RARE", base: want.base, art: want.art }, want };
  },
  sockets() { return [...new Set([...this.shown(), ...app.me.plan ? [] : state.alloc.keys()])].filter(i => T.nodes[i]?.[2] === "Socket"); },
  jewels() {
    const all = this.sockets(), near = all.length ? [] : this.jewelsFor?.near ?? [];
    if (!all.length && !near.length) return "";
    return `<h3 class="ghead">Jewels</h3>${near.length ? "<p>This build takes no jewel socket. The closest ones, with a good jewel:</p>" : ""}<ul>${this.jewelRows([...all, ...near.map(j => j.node)])}</ul>`;
  },
  jewelRows(list) {
    return list.map(id => {
      const j = this.jewel(id), label = esc(equipment.near(`Jewel ${id}`) ?? "");
      if (j?.want) return `<li${j.want.path.length ? ` data-ids="${value(j.want.path)}"` : ""}>${this.row(id, this.jewelArt(j.item), esc(j.item.base), `${j.want.path.length ? `${plural(j.want.path.length, "point")} from the complete build` : `to look for${label ? `, near ${label}` : ""}`}<br>${effects(j.want.low, j.want.high)}`)}</li>`;
      return `<li>${j ? this.row(id, this.jewelArt(j.item), `<span class="${j.item.rarity}">${esc(j.item.rarity === "UNIQUE" ? itemName(j.item) : j.item.base)}</span>`, `${j.worn ? "in" : "to put in"} the socket${label ? ` near ${label}` : ""}`)
        : this.row(id, "<i></i>", "Empty socket", label ? `near ${label}` : "")}</li>`;
    }).join("");
  },
  jewelArt: i => i.art ? `<img src="${ASSETS}/items/${esc(i.art)}" alt="" width="64" height="64">` : "<i></i>",
  jewelText(id) {
    const j = this.jewel(id), from = app.over.drops?.jewels?.[0]?.[0];
    if (!j) return `<p>Holds a jewel.${from && !app.me.plan ? ` Jewels drop from level ${from} areas.` : ""}</p>`;
    if (j.want) return `<p class="how">${j.want.path.length ? `Not in the build, ${plural(j.want.path.length, "point")} away from it once complete. A good jewel here` : "The jewel to look for"}: <b class="RARE">${esc(j.item.base)}, rare</b></p>
      <ul>${j.want.mods.flat().map(l => `<li>${esc(ranged(l))}</li>`).join("")}</ul><p class="how">${effects(j.want.low, j.want.high)} on the complete build${j.want.path.length ? ", with the way to it" : ""}, for a jewel with all of them.</p>`;
    return `<p class="how">${j.worn ? app.me.plan ? "The jewel of this build" : "Your jewel" : "The jewel to look for"}: <b class="${j.item.rarity}">${esc(j.item.rarity === "UNIQUE" ? itemName(j.item) : `${j.item.base}, rare`)}</b></p>
      <ul>${j.item.mods.map(m => `<li>${esc(j.worn ? m.line : goal.range(m))}</li>`).join("")}</ul>${j.worn ? "" : `<p class="how">Two of these modifiers already make it good.</p>`}`;
  },

  // --- The panel on the left ---
  body() {
    const act = this.act(), follows = goal.follows(), name = app.me.plan ? app.me.name : app.me.target?.name, fresh = this.live();
    const waiting = text => `<p class="loading">${text}</p>`, folded = (key, label, html) => html ? fold(`ps-${key}`, label, html) : "";
    const now = this.current(), before = this.past().flatMap(a => a.build.passives), out = [];
    if (!follows) out.push(`<p>These are the strongest passives around you. A build gives the full road.</p><p><a class="gbtn" href="#builds">Choose a build</a></p>`);
    if (fresh) {
      if (follows && this.route?.progress) out.push(`<p>You have ${this.route.progress.have} of the ${this.route.progress.all} passives of ${esc(name)}.</p>`);
      out.push(this.route ? this.next() : waiting("Calculating every path"));
    } else if (!this.road) out.push(waiting("Spreading the build over the acts"));
    else if (act) out.push(`<h3 class="ghead">In this order</h3>${now?.passives.length ? this.list(this.steps(now.passives)) : "<p>Nothing new to take in this act.</p>"}`);
    if (this.asks().length) out.push(`<h3 class="ghead">Campaign choices</h3><ul>${this.choices()}</ul>`);
    out.push(this.jewels());
    const trials = this.trials();
    if (trials.length) out.push(`<h3 class="ghead">${esc(this.ascendancy())}</h3><p>Each trial gives 2 points.</p>${this.list(trials)}`);
    if (!fresh && before.length) out.push(act ? folded("before", `From earlier acts (${before.length})`, this.list(this.steps(before))) : `<h3 class="ghead">Every key passive, in order</h3>${this.list(this.steps(before))}`);
    if (fresh && this.route) {
      const passive = n => `<li>${this.row(n.id, this.picture(state.alloc.get(n.id)?.icon ?? n.icon), esc(n.name), esc((T.nodes[n.id]?.[4] ?? []).join(", ")))}</li>`;
      if (follows && this.route.nearby.length) out.push(folded("near", `Close to you, not in the build (${this.route.nearby.length})`, this.list(this.steps(this.route.nearby))));
      if (this.route.extra.length) out.push(folded("extra", `Not used by the build (${this.route.extra.length})`, `<p>Give them back when you need the points.</p><ul>${this.route.extra.map(passive).join("")}</ul>`));
      const mine = stage().nodes.filter(n => ["Notable", "Keystone"].includes(T.nodes[n.id]?.[2]));
      if (mine.length) out.push(folded("mine", `Key passives you have (${mine.length})`, `<ul>${mine.map(passive).join("")}</ul>`));
    }
    return `${out.join("")}<p class="ps-note">Read a passive before you take it: Path of Building does not weigh every drawback.</p>`;
  },
  trials() {
    if (this.live()) return this.steps(this.route?.ascendancy ?? []);
    return this.steps([...this.past(), { build: this.current() }].flatMap(a => a.build?.ascendancy ?? []));
  },

  // --- The panel on the right ---
  points() {
    const main = ids => ids.filter(i => T.nodes[i] && !T.nodes[i][5]).length, asc = ids => ids.filter(i => T.nodes[i]?.[5]).length;
    const aim = this.shown(), own = [...state.alloc.keys()], line = (label, count) => `<div><dt>${label}</dt><dd>${app.me.plan ? count(aim) : `${count(own)}${goal.follows() && this.road ? ` of ${count(aim)}` : ""}`}</dd></div>`;
    return `<dl>${line("Passive points", main)}${line("Ascendancy points", asc)}${app.me.plan ? "" : `<div><dt>Free points</dt><dd>${fmt(app.me.points.free)}</dd></div>`}</dl>
      <div class="ps-find"><label class="well gsearch"><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M12 12 3 17M13 4a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9" fill="none" stroke="currentColor" stroke-width="2"/></svg><input type="search" id="ps-find" placeholder="Find a passive or a stat" aria-label="Find a passive or a stat" autocomplete="off" value="${esc(this.words)}"></label>
        <p id="ps-found" role="status"></p><input type="range" id="ps-zoom" min="0" max="100" aria-label="Zoom"></div>
      <div class="ps-fit">${[["act", "This act"], ["asc", "Ascendancy"], ["all", "Whole tree"]].map(([v, label]) => act("ps-fit", v === "act" && !goal.follows() ? "Your tree" : label, v, "gbtn")).join("")}</div>
      ${stage().ascendancy || !app.me.ascendancies.length ? "" : `<div class="ps-find"><label for="ps-peek">Look at an ascendancy</label><select id="ps-peek">${options(app.me.ascendancies.map(a => [a[1], a[1]]), this.ascendancy())}</select></div>`}
      <div class="ps-find">${fold("ps-sets", "Weapon set points", "<p>Books of Specialisation give up to 24 in the campaign. On the tree, each can go to a different passive in each weapon set. That only helps a build that switches weapons, so Exulux spends them as normal points.</p>")}</div>`;
  },

  // --- The passive you open, or point at ---
  text(id, live) {
    const n = T.nodes[id], own = state.alloc.get(id), r = this.gift(id), attribute = app.me.attributes[id];
    const option = (on, number, text, name, v) => live ? `<button class="opt${on ? " on" : ""}" data-act="${name}" data-v="${value(v)}" aria-pressed="${on}"><i>${number}</i><span>${text}</span></button>` : `<div class="opt${on ? " on" : ""}"><i>${number}</i><span>${text}</span></div>`;
    const lines = list => list.length ? `<ul>${list.map(l => `<li>${esc(l)}</li>`).join("")}</ul>` : "";
    let body = lines(own?.stats ?? n[4]);
    if (r?.options) body = `<p class="how">Select one option</p>${r.options.map((o, k) => [r.order[k], o, k]).sort((a, b) => a[0] - b[0]).map(([at, o, k]) => option(app.me.quests[r.id] === k, at + 1, o.map(esc).join("<br>"), "ps-option", { reward: r.id, value: k })).join("")}`;
    else if (attribute && this.editable()) body = `<p class="how">Select one option</p>${["Strength", "Dexterity", "Intelligence"].map((a, k) => option(a === attribute, k + 1, `+5 to ${a}`, "attribute", { node: id, attribute: a })).join("")}`;
    else if (n[2] === "Socket") body = this.jewelText(id);
    return `<div class="ptip"><h3>${esc(own?.name ?? n[3])}</h3>${body}${r ? `<p class="how">Reward of act ${r.act}: ${esc(r.who)}, ${esc(r.area)}</p>` : ""}</div>`;
  },
  // Passives between the character and this one
  cost(id) {
    const step = [...this.route?.route ?? [], ...this.route?.nearby ?? [], ...this.route?.ascendancy ?? []].find(s => s.id === id);
    if (step) return step.path.length;
    const from = new Map([[id, 0]]), queue = [id];
    while (queue.length) { const i = queue.shift(); if (state.alloc.has(i)) return from.get(i); for (const j of tree.links.get(i) ?? []) if (!from.has(j)) { from.set(j, from.get(i) + 1); queue.push(j); } }
    return 0;
  },
  buttons(id) {
    const r = this.gift(id);
    if (r) return app.me.quests[r.id] === undefined ? r.options ? "" : act("ps-option", "I have it", { reward: r.id, value: true }, "gbtn on") : act("ps-option", "I do not have it yet", { reward: r.id, value: false }, "gbtn");
    if (T.centre.rewards[id]) return "";
    if (!this.editable()) {
      const at = this.road?.acts.find(a => [...a.build.passives, ...a.build.ascendancy].some(s => s.path.includes(id)));
      return `<p>${this.has(id) ? at ? `This build takes it in act ${at.act}.` : "This build takes it after the campaign." : "Not part of this build."}</p>${act("hud-act", "Change it in the complete build", 0, "gbtn")}`;
    }
    if (this.has(id)) return `${act("refund", app.me.plan ? "Take it out of the build" : "Give it back", { node: id }, "gbtn")}<p><small>What only holds by it goes too.</small></p>`;
    const cost = this.cost(id);
    return act("take", `${app.me.plan ? "Add it to the build" : "Take it"}${cost ? `, ${plural(cost, "point")}` : ""}`, { node: id }, "gbtn on");
  },
  card() {
    const box = $("ps-card");
    box.hidden = this.pin === null;
    if (this.narrow()) box.style.transform = "";
    if (this.pin !== null) box.innerHTML = `${act("ps-close", "×", undefined, "ps-x")}${this.text(this.pin, true)}<div class="ps-acts">${this.buttons(this.pin)}</div>`;
    box.querySelector(".ps-x")?.setAttribute("aria-label", "Close");
    document.querySelectorAll("#ps-list [data-act=\"ps-open\"]").forEach(b => b.setAttribute("aria-pressed", +b.dataset.v === this.pin));
    tree.mark({ mark: this.pin, follow: this.pin !== null && !this.narrow() ? where => this.beside(where) : null });
  },
  narrow: () => innerWidth <= 1150,
  // Keeps the open passive beside its place on the tree while it moves; on a small window it is under the tree
  beside(where) {
    const box = $("ps-card");
    if (!box || this.pin === null) return;
    const [x, y, r] = where(this.pin), w = tree.canvas.clientWidth, h = tree.canvas.clientHeight, size_ = box.getBoundingClientRect(), z = size.ratio();
    box.classList.toggle("on", x > 0 && y > 0 && x < w && y < h);
    const gap = Math.max(18, r + 12), left = tree.pads.left + 12, right = w - tree.pads.right - 12;
    const X = x + gap + size_.width < right ? x + gap : x - gap - size_.width > left ? x - gap - size_.width : Math.max(left, right - size_.width);
    box.style.transform = `translate(${X / z}px, ${Math.max(8, Math.min(y - 50, h - tree.pads.bottom - size_.height - 8)) / z}px)`;
  },
  open(id, look = true) {
    this.pin = id;
    if (T.nodes[id][5] && !stage().ascendancy && T.nodes[id][5] !== this.ascendancy()) { this.peek = T.nodes[id][5]; this.draw(); } else this.card();
    if (look) tree.show([id], 2600, .28);
    if (this.narrow()) $("ps-card").scrollIntoView({ block: "nearest" });
  },

  // --- The tree ---
  sets() {
    const built = (this.road?.acts ?? []).filter(a => a.build), all = new Set(), out = [];
    for (const a of built) { for (const s of [...a.build.passives, ...a.build.ascendancy]) for (const i of s.path) all.add(i); out.push([...all]); }
    if (this.road?.passives.length) out.push(this.road.passives);
    return out.length ? out : [app.me.plan ? [...state.alloc.keys()] : []];
  },
  place(sets) { const act = this.act(); return sets.length > 1 && act ? Math.min(act, sets.length - 1) - 1 : sets.length - 1; },
  // Passives of the build at this act
  shown() { const sets = this.sets(); return sets[this.place(sets)] ?? []; },
  paint() {
    const sets = this.sets(), at = this.place(sets);
    // In the act the character plays, the way drawn is the one of the list: what to take next from where it is
    if (this.live() && this.route) sets[at] = [...this.route.route, ...this.route.ascendancy].flatMap(s => s.path.map(n => n.id));
    const ascendancy = this.ascendancy(), key = JSON.stringify([app.me.id, ascendancy, sets, [...state.alloc.keys()]]);
    if (this.drawn?.key !== key) {
      const pictures = new Map(stage().nodes.map(n => [n.id, n.icon]));
      for (const a of this.road?.acts ?? []) for (const s of [...a.build?.passives ?? [], ...a.build?.ascendancy ?? []]) if (s.icon) pictures.set(s.id, s.icon);
      tree.load({ sets, act: at, owned: app.me.plan ? null : new Set(state.alloc.keys()), ascendancy, pictures });
    } else if (this.drawn.at !== at) tree.setAct(at);
    this.drawn = { key, at };
    const act = this.act(), gifts = new Map(), jewels = new Map(), numbers = new Map(), count = list => list.forEach((s, i) => { if (!this.got(s.id)) numbers.set(s.id, i + 1); });
    for (const r of app.me.rewards) if (r.node) {
      const mine = app.me.quests[r.id], chosen = mine ?? this.road?.quests?.[r.id];
      gifts.set(r.node, { lit: app.me.plan ? !act || r.act <= act : mine !== undefined, number: r.options && chosen !== undefined ? r.order[chosen] + 1 : 0 });
    }
    for (const id of this.sockets()) { const j = this.jewel(id); if (j?.item.art) jewels.set(id, { picture: `${ASSETS}/items/${j.item.art}`, worn: j.worn }); }
    count(this.live() ? this.steps(this.route?.route ?? []) : act ? this.steps(this.current()?.passives ?? []) : []); count(this.trials());
    tree.mark({ gifts, jewels, numbers, trail: new Set(), found: this.search() });
  },
  search() {
    const words = this.words.toLowerCase().split(/\s+/).filter(Boolean), asc = this.ascendancy();
    const found = !words.length ? [] : Object.keys(T.nodes).filter(i => { const n = T.nodes[i]; return !tree.isStart(n) && (!n[5] || n[5] === asc) && words.every(w => `${n[3]} ${n[4].join(" ")}`.toLowerCase().includes(w)); }).map(Number);
    if ($("ps-found")) $("ps-found").textContent = words.length ? `${found.length} found` : "";
    return new Set(found);
  },
  frame() {
    const tall = this.narrow(), box = tree.canvas.getBoundingClientRect(), rect = q => document.querySelector(q)?.getBoundingClientRect();
    Object.assign(tree.pads, tall ? { left: 0, right: 0, bottom: 0 } : { left: this.folded ? 0 : (rect(".ps-list")?.right ?? 0) - box.left, right: box.right - (rect("#ps-points")?.left ?? box.right), bottom: rect(".hud")?.height ?? 0 });
  },
  look(what = "act") {
    this.frame();
    if (what === "asc") return tree.show(tree.members);
    if (what === "all") return tree.show([]);
    const main = [...this.shown(), ...app.me.plan ? [] : state.alloc.keys()].filter(i => T.nodes[i] && !T.nodes[i][5]);
    tree.show(main);
  },
  LOW: Math.log(tree.FARTHEST), HIGH: Math.log(tree.CLOSEST),
  slide() { const z = $("ps-zoom"); if (z) z.value = Math.round((Math.log(tree.scale) - this.LOW) / (this.HIGH - this.LOW) * 100); },

  draw() {
    const box = $("ps-list");
    if (!box) return;
    const y = box.scrollTop, act = this.act(), level = act ? app.over.acts.find(a => a.act === act)?.levels[1] : goal.level();
    $("ps-title").textContent = !goal.follows() ? "What to take" : act ? `Act ${act}` : "Complete build";
    $("ps-sub").textContent = goal.follows() && level ? `By level ${level}` : ""; $("ps-sub").hidden = !$("ps-sub").textContent;
    box.innerHTML = this.body(); box.scrollTop = y; box.hidden = this.folded;
    const button = $("ps-fold"); button.textContent = this.folded ? "Show the list" : "Hide the list"; button.setAttribute("aria-expanded", !this.folded);
    button.closest(".ps-list").classList.toggle("folded", this.folded);
    const typing = document.activeElement?.id;
    $("ps-points").innerHTML = this.points();
    if (["ps-find", "ps-zoom", "ps-peek"].includes(typing)) $(typing).focus();
    this.slide(); this.paint(); this.card();
  },

  // Another character: nothing calculated before is right any more
  reset() {
    if (this.who !== app.me.id) Object.assign(this, { who: app.me.id, route: null, road: null, jewelsFor: null, drawn: null, peek: null, pin: null, words: "" });
    goal.reset();
  },
  async load(keep) {
    this.reset();
    const asked = app.me, fresh = () => asked === app.me && $("ps-list"), moved = this.pin === null;
    if (this.asked !== null) { this.pin = this.asked; this.asked = null; }
    this.draw(); // what we already know stays while the rest is calculated
    if (this.pin !== null && !keep) this.open(this.pin); else if (!keep) this.look();
    const get = async (what, key) => { const data = await read(what); if (fresh()) { this[key] = data; this.draw(); if (!keep && moved && this.pin === null) this.look(); } };
    const wanted = [app.me.plan ? null : get("route", "route"), goal.follows() ? get("road", "road") : null, this.jewelry(), goal.follows() ? get("jewels", "jewelsFor") : null];
    $("ps-list").setAttribute("aria-busy", "true");
    try { await Promise.all(wanted); } catch (e) { say(e.message, true); }
    finally { $("ps-list")?.removeAttribute("aria-busy"); }
  },
  // The jewels to look for come with the gear of the act
  async jewelry() { const asked = app.me; if (goal.follows() && await goal.load() && asked === app.me) this.draw(); },
  async showAct() {
    this.pin = null; this.draw(); this.look();
    try { await this.jewelry(); } catch (e) { say(e.message, true); }
  },
};

views.passives = {
  html: () => `<h1 class="away">Passive skills</h1><section class="win ps-list" aria-labelledby="ps-title"><h2 class="win-title" id="ps-title"></h2><p class="win-sub" id="ps-sub"></p>
      <button class="gbtn" id="ps-fold" data-act="ps-fold" aria-controls="ps-list"></button><div class="win-body" id="ps-list"></div></section>
    <aside class="ps-points" id="ps-points" aria-label="Points and search"></aside><section class="win ps-card" id="ps-card" aria-label="Open passive" hidden></section><div class="ps-tip" id="ps-tip" role="tooltip" hidden></div>`,
  start() {
    tree.mount(); tree.canvas.tabIndex = 0;
    const light = e => tree.mark({ trail: new Set(JSON.parse(e.target.closest?.("[data-ids]")?.dataset.ids ?? "[]")) });
    for (const type of ["pointerover", "focusin"]) $("ps-list").addEventListener(type, light);
    for (const type of ["pointerleave", "focusout"]) $("ps-list").addEventListener(type, () => tree.mark({ trail: new Set() }));
    const box = $("ps-points");
    box.addEventListener("input", e => {
      if (e.target.id === "ps-find") { plan.words = e.target.value.trim(); tree.mark({ found: plan.search() }); }
      if (e.target.id === "ps-zoom") tree.zoom(Math.exp(plan.LOW + (plan.HIGH - plan.LOW) * e.target.value / 100) / tree.scale);
    });
    box.addEventListener("change", e => { if (e.target.id === "ps-peek") { plan.peek = e.target.value; plan.draw(); plan.look("asc"); } });
    box.addEventListener("keydown", e => { if (e.target.id === "ps-find" && e.key === "Enter" && plan.words) tree.show([...plan.search()], 900, .3); });
  },
  show: keep => plan.load(keep),
};
actions["ps-open"] = id => plan.open(id);
actions["ps-close"] = () => { const id = plan.pin; plan.pin = null; plan.card(); document.querySelector(`#ps-list [data-act="ps-open"][data-v="${id}"]`)?.focus({ preventScroll: true }); };
actions["ps-fold"] = () => { plan.folded = !plan.folded; plan.draw(); plan.frame(); tree.redraw(); };
actions["ps-fit"] = what => { plan.pin = null; plan.card(); plan.look(what); };
actions["ps-option"] = v => change("quest", v);

// The hand on the tree: drag, two fingers, wheel, arrows, and a click to open a passive
{
  const cv = tree.canvas, hands = new Map(), here = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const only = f => e => { if (app.view === "passives" && $("ps-tip")) f(e); }, hide = () => { $("ps-tip").hidden = true; };
  let moved = 0;
  cv.addEventListener("pointerdown", only(e => { if (!hands.size) moved = 0; hands.set(e.pointerId, here(e)); cv.setPointerCapture(e.pointerId); }));
  cv.addEventListener("pointermove", only(e => {
    const now = here(e), was = hands.get(e.pointerId);
    if (was) {
      const other = [...hands].find(([id]) => id !== e.pointerId)?.[1];
      if (other) { tree.zoom(Math.hypot(now[0] - other[0], now[1] - other[1]) / (Math.hypot(was[0] - other[0], was[1] - other[1]) || 1), ...other); plan.slide(); } else tree.pan(now[0] - was[0], now[1] - was[1]);
      moved += Math.hypot(now[0] - was[0], now[1] - was[1]); hands.set(e.pointerId, now);
      if (moved > 4) hide();
      return;
    }
    const id = tree.at(...now), tip = $("ps-tip"), z = size.ratio();
    cv.style.cursor = id ? "pointer" : "";
    if (!id || id === plan.pin) return hide();
    tip.innerHTML = plan.text(id); tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.transform = `translate(${Math.max(8, Math.min(e.clientX + 18, innerWidth - r.width - 10)) / z}px, ${Math.max(8, Math.min(e.clientY + 18, innerHeight - r.height - 10)) / z}px)`;
  }));
  const drop = only(e => {
    const held = hands.delete(e.pointerId);
    if (!held || e.type !== "pointerup" || moved > 4) return;
    const id = tree.at(...here(e));
    hide();
    if (id) plan.open(id, false);
  });
  cv.addEventListener("pointerup", drop); cv.addEventListener("pointercancel", drop);
  cv.addEventListener("pointerleave", only(hide));
  cv.addEventListener("wheel", only(e => { e.preventDefault(); tree.zoom(Math.exp(-e.deltaY / 500), ...here(e)); plan.slide(); }), { passive: false });
  cv.addEventListener("keydown", only(e => {
    const move = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
    if (move) { e.preventDefault(); tree.pan(...move); }
    if (e.key === "+" || e.key === "=") tree.zoom(1.3);
    if (e.key === "-") tree.zoom(1 / 1.3);
    plan.slide();
  }));
  document.addEventListener("keydown", only(e => { if (e.key === "Escape" && plan.pin !== null) actions["ps-close"](); }));
  addEventListener("resize", only(() => { plan.frame(); plan.card(); }));
}
actions.refund = v => change("refund", v, "Passive refunded");
actions.attribute = v => change("attribute", v, `Now gives ${v.attribute}`);
