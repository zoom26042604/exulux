// "Now": what to do now. Passives, gems, gear, and what the game has just announced.
const rewardGain = r => r.points ? `${plural(r.points, "passive point")}` : (r.mods ?? []).join(", ") || r.options.map(o => o.join(" and ")).join(", or ");

const live = {
  html() {
    const l = app.live;
    if (!l || app.me.plan) return "";
    if (!l.on) return `<h2>Follow my game</h2><p>Exulux can read the game's own log file to see your zone, your level and the passives you take. You confirm every change. It never touches the game, and it skips the chat.</p>
      <p>${l.found ? act("follow", "Follow my game", { on: true }) : `<a class="button" href="#settings">Show where the game is</a>`}</p>`;
    const here = l.here.map(r => `<li><b>${esc(r.who)}</b><small>${esc(rewardGain(r))}${r.turnIn === l.scene ? `, after ${esc(r.area)}` : r.turnIn ? `, handed in at ${esc(r.turnIn)}` : ""}</small></li>`).join("");
    return `${this.changes(l.changes)}<h2>${l.scene ? esc(l.scene) : "Waiting for the game"}</h2>
      ${here ? `<p>Permanent rewards you have not taken here:</p><ul class="plain-list">${here}</ul>` : l.scene ? "<p>No permanent reward left for you in this zone.</p>" : "<p>Enter a zone and its rewards will show here.</p>"}`;
  },

  changes(c) {
    if (!c) return "";
    const attributes = c.allocated.filter(n => n.attribute), others = c.allocated.filter(n => !n.attribute);
    const names = [...others, ...c.refunded].length;
    return `<form class="news" id="news"><h2>The game says you changed something</h2><ul class="plain-list">
      ${c.level ? `<li>You are now level ${c.level}</li>` : ""}
      ${others.length ? `<li>Took ${others.map(n => esc(n.name)).join(", ")}</li>` : ""}
      ${attributes.map(n => `<li><label>Took an attribute passive <select data-attribute="${esc(n.sid)}">${options([["Intelligence", "Intelligence"], ["Strength", "Strength"], ["Dexterity", "Dexterity"]], "Intelligence")}</select></label></li>`).join("")}
      ${c.refunded.length ? `<li>Refunded ${c.refunded.map(n => esc(n.name)).join(", ")}</li>` : ""}
      ${c.points.map(p => `<li><label>${plural(p.points, "passive point")} received${p.scene ? ` in ${esc(p.scene)}` : ""}, from <select data-reward>${
        options([...p.rewards.map(id => [id, app.me.rewards.find(r => r.id === id).who]), ["", "something else"]], p.rewards[0])}</select></label></li>`).join("")}</ul>
      <p class="row">${act("news", names || attributes.length || c.level || c.points.length ? "Update my character" : "Update", true)}${act("news", "Not this character", false, "link")}</p></form>`;
  },

  // Redraws only if something changed, so as not to close a choice in progress
  async update() {
    if (!app.me || app.me.plan || document.hidden) return;
    try {
      const now = await read("live");
      if (JSON.stringify(now) === JSON.stringify(app.live)) return;
      const was = !!app.live?.on;
      app.live = now;
      if (app.view === "now" && was !== !!now.on) return draw(true); // the block moves to the top once on
      if ($("live")) $("live").innerHTML = this.html();
      $("zone").textContent = now.scene ? `In ${now.scene}` : "";
    } catch { /* the next try will tell if the server has stopped */ }
  },
};

const step = (s, i, all, free) => {
  const cost = s.path.length, before = all.slice(0, i + 1).reduce((n, x) => n + x.path.length, 0);
  const nodes = all.slice(0, i + 1).flatMap(x => x.path.map(n => n.sid));
  return `<li class="${before <= free ? "ready" : ""}"><button class="step" data-node="${s.id}">${s.icon ? `<img src="${icon(s.icon)}" alt="" width="64" height="64">` : "<i></i>"}
    <span><b>${esc(s.name)}</b><small>${plural(cost, "point")}${cost > 1 ? `, through ${esc([...new Set(s.path.slice(0, -1).map(n => n.name))].join(", "))}` : ""}</small></span></button>
    ${effect(s.dps, s.ehp)}${before <= free ? act("take", i ? "Take up to here" : "Take", { nodes }, "link") : `<small>${plural(before - Math.max(0, free), "more point")}</small>`}</li>`;
};

// One line per skill: its gem, what to add with their names, and what it brings
const gemRow = g => {
  const early = g.from > app.me.level, worse = !g.new && g.dps < -.005, adds = g.add;
  return `<li><button class="gem-lead" data-gem="${esc(g.skill)}" aria-label="${esc(g.skill)}">${gemArt(g.cards[g.skill])}</button>
    <div><h3>${g.new ? "Add " : ""}${esc(g.skill)}${early ? ` <small>at level ${g.from}</small>` : ""}</h3>
      ${adds.length ? `<p class="gem-adds">${g.new ? "with" : "add"} ${adds.map(n => `<button data-gem="${esc(n)}">${gemArt(g.cards[n])}${esc(n)}</button>`).join(" ")}</p>` : ""}
      ${g.remove.length ? `<p class="hint">in place of ${g.remove.map(esc).join(", ")}</p>` : ""}</div>
    <div class="gem-end">${worse ? `<small>${percent(g.dps)} damage today</small>` : g.dps != null ? gain(g.dps, "damage") : ""}
      ${early ? "" : act("use-gems", "I have these", { name: g.skill, supports: g.supports }, "link")}</div></li>`;
};

const noGear = "<p>Your character wears nothing yet. Paste an item from the game on the Gear page and choose “Wear it”.</p>";
const gearRow = g => `<li><div class="gear-head"><h3>${esc(equipment.label(g.slot))}</h3>${worn(g)}${effects(g.low, g.high)}</div>${socketNote(g)}
  <p>${g.rarity === "UNIQUE" ? "Its modifiers never change, so the gain comes from a good rare. Look" : "Look"} for ${g.look.slice(0, 4).map(m => `<span class="mod">${m.tiers[m.best - 1].lines.map(l => esc(ranged(l))).join(" and ")}</span>`).join(", ")}.</p></li>`;

const advice = {
  passives(a) {
    const free = app.me.points.free, t = a.target;
    const head = free > 0 ? `You have ${plural(free, "point")} to spend.` : free < 0 ? `Your tree uses ${plural(-free, "point")} more than your level and rewards give. Check your level and the Campaign page.` : "Your next points, best first.";
    const some = a.route.slice(0, 3);
    return `<h2>Next passives</h2><p>${head}${t ? "" : ` These are the strongest near you. For a full route, <a href="#builds">aim for a build</a>.`}</p>
      ${some.length ? `<ol class="steps">${some.map((s, i) => step(s, i, some, free)).join("")}</ol>` : t ? `<p>You have every passive of ${esc(t.name)}. Choose what comes next on the Builds page.</p>` : ""}
      <p class="then"><a class="button" href="#passives">See the route on the tree</a></p>`;
  },
  // What helps today is shown. Gems of a later level, or that would lower the damage for now, are folded
  gems(a) {
    if (!a.target) return "";
    const late = g => g.from > app.me.level || !g.new && g.dps < -.005;
    const now = a.gems.filter(g => !late(g)), later = a.gems.filter(late).sort((x, y) => x.from - y.from), list = l => `<ul class="gem-list">${l.map(gemRow).join("")}</ul>`;
    return `<h2>Skill gems</h2>${now.length ? list(now) : `<p>Your gems match ${esc(a.target.name)}${later.length ? " for your level" : ""}.</p>`}
      ${later.length ? fold("later-gems", `Later: ${later.map(g => esc(g.skill)).join(", ")}`, list(later)) : ""}`;
  },
};

views.now = {
  html: () => {
    const t = app.me.target;
    const follow = `<section id="live" class="live"></section>`, on = app.live?.on;
    return `${on || t ? `<div class="now-top">${on ? follow : ""}${t ? `<p class="aim">Aiming for <b>${esc(t.name)}</b>, a level ${t.level} build.<span id="progress"></span> ${act("road-now", "See it act by act", undefined, "link")}</p>` : ""}</div>` : ""}
      <div class="now"><section id="next"><h2>Next passives</h2><p class="loading">Calculating every path</p></section>
      <section id="gems"></section><section id="weak"><h2>Gear to replace first</h2><p class="loading">Calculating every slot</p></section></div>
      ${t ? `<section id="vendor"></section>` : ""}${on ? "" : follow}`;
  },
  async show() {
    $("live").innerHTML = live.html();
    const a = await fill("next", "advice", x => advice.passives(x));
    if (!a || !$("gems")) return;
    // Advice contains gems the character does not have: add their details
    for (const g of a.gems) Object.assign(B.gems, g.cards);
    $("gems").innerHTML = advice.gems(a);
    if (a.progress && $("progress")) $("progress").textContent = ` You have ${a.progress.have} of its ${a.progress.all} passives.`;
    state.planned = new Set(a.route.flatMap(s => s.path.map(n => n.id)));
    await fill("weak", "gear", list => `<h2>Gear to replace first</h2>${list.length ? `<ul class="gear-list">${list.slice(0, 3).map(gearRow).join("")}</ul>` : noGear}
      <p><a class="button" href="#gear">${list.length ? "See every slot" : "Add an item"}</a></p>`);
    if ($("vendor")) await fill("vendor", "vendor-search", r => goal.vendor(r));
  },
};

actions.follow = v => change("log", v, v.on ? "Following your game" : "Stopped following your game").then(() => live.update());
actions["road-now"] = () => { location.hash = "campaign"; };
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
