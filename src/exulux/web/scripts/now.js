const rewardGain = r => r.points ? `${plural(r.points, "passive point")}` : (r.mods ?? []).join(", ") || r.options.map(o => o.join(" and ")).join(", or ");

const live = {
  html() {
    const l = app.live;
    if (!l || app.me.plan) return "";
    if (!l.on) return `<h3 class="ghead">Follow my game</h3><p>Exulux can read the game's own log file to see your zone, your level and the passives you take. You confirm every change. It never touches the game, and it skips the chat.</p>
      <p>${l.found ? act("follow", "Follow my game", { on: true }, "gbtn") : `<a class="gbtn" href="#settings">Show where the game is</a>`}</p>`;
    const here = l.here.map(r => `<li><b>${esc(r.who)}</b><small>${esc(rewardGain(r))}${r.turnIn === l.scene ? `, after ${esc(r.area)}` : r.turnIn ? `, handed in at ${esc(r.turnIn)}` : ""}</small></li>`).join("");
    return `${this.changes(l.changes)}<h3 class="ghead">${l.scene ? `You are in ${esc(l.scene)}` : "Waiting for the game"}</h3>
      ${here ? `<p>Permanent rewards you have not taken here:</p><ul class="nw-news">${here}</ul>` : l.scene ? "<p>No permanent reward left for you in this zone.</p>" : "<p>Enter a zone and its rewards will show here.</p>"}`;
  },

  changes(c) {
    if (!c) return "";
    const attributes = c.allocated.filter(n => n.attribute), others = c.allocated.filter(n => !n.attribute);
    const names = [...others, ...c.refunded].length;
    return `<form class="news" id="news"><h3 class="ghead">The game says you changed something</h3><ul class="nw-news">
      ${c.level ? `<li>You are now level ${c.level}</li>` : ""}
      ${c.penalty ? `<li>You reached a new act: elemental resistances are now at ${fmt(c.penalty)}%</li>` : ""}
      ${others.length ? `<li>Took ${others.map(n => esc(n.name)).join(", ")}</li>` : ""}
      ${attributes.map(n => `<li><label>Took an attribute passive <select data-attribute="${esc(n.sid)}">${options([["Intelligence", "Intelligence"], ["Strength", "Strength"], ["Dexterity", "Dexterity"]], "Intelligence")}</select></label></li>`).join("")}
      ${c.refunded.length ? `<li>Refunded ${c.refunded.map(n => esc(n.name)).join(", ")}</li>` : ""}
      ${c.points.map(p => `<li><label>${plural(p.points, "passive point")} received${p.scene ? ` in ${esc(p.scene)}` : ""}, from <select data-reward>${
        options([...p.rewards.map(id => [id, app.me.rewards.find(r => r.id === id).who]), ["", "something else"]], p.rewards[0])}</select></label></li>`).join("")}</ul>
      <p class="row">${act("news", names || attributes.length || c.level || c.points.length ? "Update my character" : "Update", true, "gbtn on")}${act("news", "Not this character", false, "gbtn")}</p></form>`;
  },

  // Redraws only if something changed, so as not to close a choice in progress
  async update() {
    if (!app.me || app.me.plan || document.hidden) return;
    try {
      const heard = await read("live");
      if (JSON.stringify(heard) === JSON.stringify(app.live)) return;
      app.live = heard;
      if ($("live")) $("live").innerHTML = this.html();
      $("zone").textContent = zone();
    } catch { /* the next try will tell if the server has stopped */ }
  },
};

// "Now": the act on the left, the way on the tree behind, and what to do on the right.
// In the act the character plays, the list starts from what it has. In another act, or for a planned build, it is what the build takes there
const now = {
  who: null, data: null, gear: null, vendor: null, // data: passives and gems to take now

  // One thing to do. The line opens its page, the button beside it does it
  deed: (open, picture, name, note, button = "") => `<li class="nw-deed"><button class="ps-row" ${open}>${picture}<span><b>${name}</b><small>${note}</small></span></button>${button}</li>`,
  go: (page, id) => `data-act="now-open" data-v="${value([page, id])}"`,
  notes: list => list.filter(Boolean).join("<br>"),

  passives(a) {
    const free = app.me.points.free, name = app.me.target?.name, some = a.route.slice(0, 4);
    let spent = 0;
    const row = (s, i) => {
      spent += s.path.length;
      const nodes = a.route.slice(0, i + 1).flatMap(x => x.path.map(n => n.sid)), left = spent - Math.max(0, free);
      return this.deed(this.go("passives", s.id), plan.picture(s.icon), esc(s.name), this.notes([plural(s.path.length, "point"), effect(s.dps, s.ehp), left > 0 && `${plural(left, "more point")} needed`]),
        left > 0 ? "" : act("take", i ? "Take up to here" : "Take", { nodes }, "gbtn"));
    };
    const head = free > 0 ? `You have ${plural(free, "point")} to spend.` : free < 0 ? `<span class="down">Your tree uses ${plural(-free, "point")} more than your level and rewards give.</span> Check your level and the <a href="#campaign">Campaign page</a>.` : "No point to spend. This is what comes next, most gain per point first.";
    return `<h3 class="ghead">Passives</h3>${some.length ? `<p>${head}</p><ul>${some.map(row).join("")}</ul>` : name ? `<p>You have every passive of ${esc(name)}. Choose what comes next on the <a href="#builds">Builds page</a>.</p>` : "<p>No passive near you brings damage or survival that Path of Building can measure.</p>"}`;
  },
  // Gems of a later level, or that would lower the damage for now, are folded
  gems(a) {
    if (!app.me.target) return "";
    const late = g => g.from > app.me.level || !g.new && g.dps < -.005, soon = a.gems.filter(g => !late(g)), later = a.gems.filter(late).sort((x, y) => x.from - y.from);
    const list = l => `<ul>${l.map(g => this.deed(this.go("gems", g.skill), gemArt(g.cards[g.skill]), esc(g.skill), this.notes([g.new && "new skill", g.add.length && `add ${g.add.map(esc).join(", ")}`, g.remove.length && `take out ${g.remove.map(esc).join(", ")}`,
      g.dps != null && gain(g.dps, g.dps < 0 ? "damage today" : "damage"), g.from > app.me.level && `from level ${g.from}`]), g.from > app.me.level ? "" : act("use-gems", "I have it", { name: g.skill, supports: g.supports }, "gbtn"))).join("")}</ul>`;
    return `<h3 class="ghead">Gems to socket</h3>${soon.length ? list(soon) : `<p>Your gems match ${esc(app.me.target.name)}${later.length ? " for your level" : ""}.</p>`}${later.length ? fold("later-gems", `Later: ${plural(later.length, "gem")}`, list(later)) : ""}`;
  },
  picture: i => i?.art ? `<img src="${ASSETS}/items/${esc(i.art)}" alt="">` : "<i></i>",
  replace(list) {
    if (!list.length) return `<h3 class="ghead">Gear to replace first</h3><p>Your character wears nothing yet. Copy an item in game, paste it in <a href="#gear">Inventory</a> and choose “Wear it”.</p>`;
    return `<h3 class="ghead">Gear to replace first</h3><ul>${list.slice(0, 3).map(g => { const m = g.look[0]; return this.deed(this.go("gear", g.slot), this.picture(equipment.find(g.slot)), esc(equipment.label(g.slot)), this.notes([worn(g), m && `look for <span class="mod">${m.tiers[m.best - 1].lines.map(l => esc(ranged(l))).join(" and ")}</span>`, effects(g.low, g.high)])); }).join("")}</ul>`;
  },

  // What the build takes in an act that is not the one being played
  planned(a) {
    const b = a?.build, g = goal.data.get(plan.act()), gear = (g?.stage.items ?? []).filter(i => !/Charm|Flask|Jewel/.test(i.slot));
    const passive = p => this.deed(this.go("passives", p.id), plan.picture(p.icon), esc(p.name), this.notes([p.path.every(n => plan.got(n)) ? "taken" : plural(p.cost, "point"), p.dps == null ? "" : effect(p.dps, p.ehp)]));
    const gems = b ? b.gems.map(x => [x.name, x.new ? `new skill, from level ${x.level}` : "", x.supports]) : (g?.skills ?? []).map(x => [x.name, "", x.supports ?? []]);
    const block = (title, list) => list.length ? `<h3 class="ghead">${title}</h3><ul>${list.join("")}</ul>` : "";
    return `${b ? block("Passives", [...b.passives, ...b.ascendancy].map(passive)) || `<h3 class="ghead">Passives</h3><p>Nothing new to take in this act.</p>` : ""}
      ${block(b ? "Gems to socket" : "Gems", gems.map(([name, note, supports]) => this.deed(this.go("gems", name), gemArt(B.gems[name]), esc(name), this.notes([note, supports.length && `${b && !note ? "add" : "with"} ${supports.map(esc).join(", ")}`]))))}
      ${b?.gone.length ? `<p>You no longer need ${b.gone.map(esc).join(" and ")}.</p>` : ""}
      ${block("Gear to look for", gear.map(i => this.deed(this.go("gear", i.slot), this.picture(i), `<span class="${i.rarity}">${esc(i.rarity === "UNIQUE" ? itemName(i) : i.base)}</span>`, esc(equipment.label(i.slot).toLowerCase()))))}${g ? "" : `<p class="loading">Calculating the gear of this act</p>`}`;
  },

  todo(a) {
    const wait = text => `<p class="loading">${text}</p>`;
    if (!plan.live()) return this.data ? this.planned(a) : wait("Spreading the build over the acts");
    return `<div id="nw-next">${this.data?.advice ? this.passives(this.data.advice) + this.gems(this.data.advice) : wait("Calculating every path")}</div>
      ${this.gear ? this.replace(this.gear) : wait("Calculating every slot")}<div id="nw-vendor">${this.vendor ?? ""}</div>`;
  },
  about(a) {
    const name = app.me.target?.name, p = this.data?.advice?.progress, back = heroes().find(c => c.class === app.me.class);
    return `${app.over.league.late ? `<p class="down">A game patch came out after Path of Building's data, so some numbers may be out of date.</p>` : ""}
      <p>${app.me.plan ? `You are looking at a planned build.${back ? ` ${act("open", `Back to ${esc(back.name)}`, { id: back.id }, "nw-link")}` : ""}` : name ? `${esc(app.me.name)} follows ${esc(name)}.${p ? ` You have ${p.have} of its ${p.all} passives.` : ""}` : `No build to follow: these are the strongest passives around you. <a href="#builds">Choose a build</a> to know what to take, act by act.`}</p>
      <div id="live">${live.html()}</div>
      ${a?.focus.length ? `<h3 class="ghead">Do not miss</h3><dl class="cp-focus">${a.focus.map(f => `<dt>${esc(f.what)}</dt><dd>${esc(f.why)}</dd>`).join("")}</dl>` : ""}`;
  },

  draw() {
    if (!$("nw-todo")) return;
    const at = plan.act(), a = this.data?.road.acts.find(x => x.act === at), levels = app.over.acts.find(x => x.act === at)?.levels, top = $("nw-todo").scrollTop;
    $("nw-act").textContent = at ? `Act ${road.roman(at)}` : "Complete build";
    $("nw-level").textContent = levels ? `Level ${levels[0]} to ${levels[1]}` : goal.level() ? `Level ${goal.level()}` : "";
    if (!$("news")?.contains(document.activeElement)) $("nw-about").innerHTML = this.about(a);
    $("nw-todo").innerHTML = this.todo(a); $("nw-todo").scrollTop = top;
  },
  tree() {
    const box = tree.canvas.getBoundingClientRect(), rect = id => $(id).closest(".win").getBoundingClientRect();
    Object.assign(tree.pads, { left: rect("nw-about").right - box.left, right: box.right - rect("nw-todo").left, bottom: document.querySelector(".hud").offsetHeight });
    plan.paint(); tree.mark({ mark: null, follow: null });
    tree.show([...plan.shown(), ...app.me.plan ? [] : state.alloc.keys()].filter(i => T.nodes[i] && !T.nodes[i][5]));
  },

  async load() {
    if (this.who !== app.me.id) Object.assign(this, { who: app.me.id, data: null, gear: null, vendor: null });
    const asked = app.me, fresh = () => asked === app.me && $("nw-todo");
    plan.reset(); this.draw(); this.tree();
    try {
      const [lay, advice] = await Promise.all([read("road"), app.me.plan ? null : read("advice"), goal.follows() && goal.load()]);
      if (!fresh()) return;
      for (const g of advice?.gems ?? []) Object.assign(B.gems, g.cards); // gems the character does not have yet
      this.data = { road: lay, advice }; plan.route = advice; plan.road = goal.follows() ? lay : null;
      this.draw(); this.tree();
      if (app.me.plan) return;
      const gear = await read("gear");
      if (!fresh()) return;
      this.gear = gear; this.draw();
      if (!goal.follows()) return;
      const found = await read("vendor-search");
      if (fresh()) { this.vendor = found.searches.length ? fold("vendor", "Vendor search", `<p>Paste it in the search box of a vendor or of your stash: what this build wants lights up.</p>${loot.searches(found)}`) : ""; this.draw(); }
    } catch (e) { if (fresh()) say(e.message, true); }
  },
  async showAct() {
    this.draw(); this.tree();
    try { if (goal.follows() && await goal.load()) this.draw(); } catch (e) { say(e.message, true); }
  },
};

views.now = {
  html: () => `<h1 class="away">Now</h1><section class="win nw-side"><h2 class="win-title" id="nw-act"></h2><p class="win-sub" id="nw-level"></p><div class="win-body" id="nw-about"></div></section>
    <section class="win nw-side nw-list"><h2 class="win-title">To do</h2><div class="win-body" id="nw-todo"></div></section>`,
  start: () => tree.mount(),
  show: () => now.load(),
};

actions["now-open"] = ([page, id]) => {
  if (page === "passives") plan.asked = id;
  if (page === "gems") bench.asked = id;
  if (page === "gear") Object.assign(bag, { asked: true, item: id, tool: null, edit: false, rival: null, mode: plan.live() && !app.me.plan ? "worn" : "aim" });
  location.hash = page;
};
actions.follow = v => change("log", v, v.on ? "Following your game" : "Stopped following your game").then(() => live.update());
actions.take = v => change("take", v, "Added to your tree");
actions.news = async accept => {
  const form = $("news"), pick = s => [...form.querySelectorAll(s)];
  const attributes = Object.fromEntries(pick("[data-attribute]").map(s => [s.dataset.attribute, s.value]));
  const rewards = [...new Set(pick("[data-reward]").map(s => s.value).filter(Boolean))];
  await change("apply-log", { end: app.live.changes.end, accept, attributes, rewards }, accept ? "Character updated" : "Ignored");
  app.live = null;
  live.update();
};
actions["use-gems"] = v => {
  const list = app.me.skills.map(s => ({ ...s })), old = list.find(s => s.name === v.name);
  old ? old.supports = v.supports : list.push({ name: v.name, level: null, supports: v.supports });
  return change("skills", { skills: list }, `${v.name} updated`);
};
