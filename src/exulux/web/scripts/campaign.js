// "Campaign": the road act by act. Each step is a node of a path, as in the passive tree; permanent rewards are the notable ones.
const road = {
  act: null, who: null, data: null,
  reward: id => app.me.rewards.find(r => r.id === id),
  done: s => s.reward ? app.me.quests[s.reward] !== undefined : road.data.done.includes(s.id),
  nowIn: () => (road.data.acts.find(a => app.me.level <= a.levels[1]) ?? road.data.acts.at(-1)).act,

  tabs() {
    return `<div class="act-tabs" role="group" aria-label="Acts">${this.data.acts.map(a => {
      const done = a.steps.filter(this.done).length;
      return `<button data-act="road-act" data-v="${a.act}" aria-pressed="${a.act === this.act}"><b>Act ${a.act}</b><small>Level ${a.levels[0]} to ${a.levels[1]}</small>
        <small class="${done === a.steps.length ? "up" : ""}">${done} of ${a.steps.length} done</small></button>`;
    }).join("")}</div>`;
  },

  // The options of a reward. An empty value: not taken yet
  choices(r) {
    const got = app.me.quests[r.id];
    return `<fieldset><legend class="away">${esc(r.who)}</legend>${[["", "Not yet"], ...r.options.map((o, i) => [i, o.join(", ")])].map(([v, label]) =>
      `<label><input type="radio" name="${r.id}" data-reward-pick="${r.id}" value="${v}"${(got ?? "") === v ? " checked" : ""}><span class="${v === "" ? "" : "mod"}">${esc(label)}</span></label>`).join("")}</fieldset>`;
  },

  step(s, next) {
    const r = s.reward && this.reward(s.reward), done = this.done(s), here = app.live?.scene === s.area, id = `step-${esc(s.id)}`;
    const tick = r?.options ? `<i class="node"></i>` : `<input class="node" type="checkbox" id="${id}" ${r ? `data-reward-check="${r.id}"` : `data-step="${esc(s.id)}"`}${done ? " checked" : ""} aria-label="${esc(`${s.area}: ${s.do}`)}">`;
    const where = `<b>${esc(s.area)}</b>${s.level ? `<small>level ${s.level}</small>` : ""}${s.optional ? "<small>optional</small>" : ""}${here ? "<small class=\"up\">you are here</small>" : ""}`;
    return `<li class="${[r && "prize", done && "done", s === next && "next"].filter(Boolean).join(" ")}"><span class="mark">${tick}</span>
      <div>${r?.options ? `<p class="where">${where}</p>` : `<label class="where" for="${id}">${where}</label>`}
        <p>${esc(s.do)}</p>${!r ? "" : r.options ? this.choices(r) : `<p class="mod">${esc(rewardGain(r))}${r.turnIn ? `<small> handed in at ${esc(r.turnIn)}</small>` : ""}</p>`}${
        r?.unconfirmed ? "<small>Not confirmed by a second source</small>" : ""}</div></li>`;
  },

  build(a) {
    const b = a.build;
    if (!b) return `<h3>Your build</h3><p>Aim for a build, and this column will tell you which passives, gems and items to get in each act.</p><p><a class="button" href="#builds">Choose a build</a></p>`;
    const taken = p => !this.data.own && p.path.every(n => state.alloc.has(n));
    return `<h3>${this.data.own ? "This build" : esc(this.data.name)} in act ${a.act}</h3>
      ${b.gems.length ? `<h4>Gems to get</h4><ul class="road-gems">${b.gems.map(g => `<li><button data-gem="${esc(g.name)}">${gemPicture(g.name)}<span><b>${esc(g.name)}</b><small>${g.new ? `new, from level ${g.level}` : "add these supports"}</small></span></button>
        ${g.supports.length ? `<p class="with">${g.supports.map(x => `<button data-gem="${esc(x)}" aria-label="${esc(x)}">${gemPicture(x)}</button>`).join("")}</p>` : ""}</li>`).join("")}</ul>` : ""}${b.gone.length ? `<p>You no longer need ${b.gone.map(esc).join(" and ")}.</p>` : ""}
      <h4>Passives, in this order</h4>${b.passives.length ? `<ol class="road-passives">${b.passives.map(p => `<li><button class="step" data-node="${p.id}">${p.icon ? `<img src="${icon(p.icon)}" alt="" width="64" height="64">` : "<i></i>"}
        <span><b>${esc(p.name)}</b><small>${plural(p.cost, "point")}${taken(p) ? ", <span class=\"up\">taken</span>" : ""}</small></span></button>${p.dps == null ? "" : effect(p.dps, p.ehp)}</li>`).join("")}</ol>
        <p>${act("road-tree", "Show them on the tree", a.act, "link")}</p>` : "<p>This build has no more passives to take here.</p>"}
      ${b.ascendancy.length ? `<h4>Ascendancy, after the trial</h4><ol class="road-passives">${b.ascendancy.map(p => `<li><button class="step" data-node="${p.id}">${p.icon ? `<img src="${icon(p.icon)}" alt="" width="64" height="64">` : "<i></i>"}
        <span><b>${esc(p.name)}</b><small>${plural(p.cost, "point")}${taken(p) ? ", <span class=\"up\">taken</span>" : ""}</small></span></button>${p.dps == null ? "" : effect(p.dps, p.ehp)}</li>`).join("")}</ol>` : ""}
      <h4>Gear and gems</h4><p class="row"><a class="button" href="#gear">Gear to have by the end of act ${a.act}</a><a class="link" href="#gems">All the gems</a></p>`;
  },

  // Rewards no step mentions
  rest: list => `<ul class="plain-list rest">${list.map(r => `<li>${r.options ? `<b>${esc(r.who)}</b>${road.choices(r)}` : `<label class="tick"><input type="checkbox" data-reward-check="${r.id}"${app.me.quests[r.id] !== undefined ? " checked" : ""}>
    <span><b>${esc(r.who)}</b> <span class="mod">${esc(rewardGain(r))}</span> <small>${r.unconfirmed ? "not confirmed by a second source" : esc(r.area)}</small></span></label>`}</li>`).join("")}</ul>`,

  draw() {
    const box = $("road");
    if (!box || !this.data) return;
    if (!this.data.acts.length) { box.innerHTML = app.me.rewards.length ? this.rest(app.me.rewards) : "<p>The campaign of this league is not described yet.</p>"; return; }
    const a = this.data.acts.find(x => x.act === this.act), next = a.steps.find(s => !this.done(s) && !s.optional);
    const listed = new Set(this.data.acts.flatMap(x => x.steps.map(s => s.reward))), others = app.me.rewards.filter(r => r.act === a.act && !listed.has(r.id));
    box.innerHTML = `${this.tabs()}<div class="road"><div><h3>Where to go</h3><ol class="path">${a.steps.map(s => this.step(s, next)).join("")}</ol>${others.length ? this.rest(others) : ""}</div>
      <div class="aside"><section><h3>Focus on this first</h3><dl class="focus">${a.focus.map(f => `<dt>${esc(f.what)}</dt><dd>${esc(f.why)}</dd>`).join("")}</dl></section>
        <section><h3>Last boss: ${esc(a.boss.name)}</h3><p>${esc(a.boss.tip)}</p></section><section>${this.build(a)}</section></div></div>`;
  },
};

views.campaign = {
  html() {
    const left = app.me.rewards.filter(r => app.me.quests[r.id] === undefined), points = left.reduce((n, r) => n + (r.points ?? 0), 0), name = app.me.plan ? app.me.name : app.me.target?.name;
    return `<section><h2>${name ? `${esc(name)}, act by act` : "The campaign, act by act"}</h2><p>${left.length ? `${plural(left.length, "permanent reward")} left${points ? `, with ${plural(points, "passive point")}` : ""}.` : "You have every permanent reward."} Tick what you have done: rewards change your numbers.</p>
      <div id="road"><p class="loading">Spreading the build over the acts</p></div></section>`;
  },
  async show() {
    if (road.who !== app.me.id) { road.who = app.me.id; road.act = road.data = null; }
    road.draw(); // what we already have, while the rest is calculated
    try {
      const [data] = await Promise.all([read("road"), bank.load()]);
      if (road.who !== app.me?.id) return;
      road.data = data; goal.reset(); road.act = data.acts.length ? goal.act || road.nowIn() : null;
      const focus = document.activeElement?.id;
      road.draw();
      if (focus) $(focus)?.focus({ preventScroll: true });
    } catch (e) { say(e.message, true); }
  },
};
actions["road-act"] = n => { road.act = goal.act = n; goal.picked = true; road.draw(); document.querySelector(`[data-act="road-act"][data-v="${n}"]`)?.focus({ preventScroll: true }); };
actions["road-tree"] = act => {
  goal.act = act; goal.picked = true;
  location.hash = "passives";
};
document.addEventListener("change", async e => {
  const { rewardCheck, rewardPick, step: id } = e.target.dataset;
  if (rewardCheck) change("quest", { reward: rewardCheck, value: e.target.checked });
  if (rewardPick) change("quest", { reward: rewardPick, value: e.target.value === "" ? false : +e.target.value });
  if (!id) return;
  const done = e.target.checked, focus = e.target.id;
  road.data.done = done ? [...road.data.done, id] : road.data.done.filter(x => x !== id);
  road.draw(); $(focus)?.focus({ preventScroll: true });
  try { await send("step", { step: id, done }); } catch (x) { say(x.message, true); }
});
