// "Campaign": where to go in the act, what to pick up for good, and what the last boss does. Ticking a reward changes the numbers.
const road = {
  who: null, data: null,
  // The complete build comes after the last act: it shows that one
  act() { const at = goal.act ?? goal.mine(); return this.data.acts.find(a => a.act === at) ?? this.data.acts.at(-1); },
  reward: id => app.me.rewards.find(r => r.id === id),
  got: r => app.me.quests[r.id] !== undefined,
  done: s => s.reward ? app.me.quests[s.reward] !== undefined : road.data.done.includes(s.id),
  roman: n => ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][n - 1] ?? n,

  gift(r) {
    const from = `${r.turnIn ? `<small>Handed in at ${esc(r.turnIn)}.</small>` : ""}${r.unconfirmed ? "<small>Not confirmed by a second source.</small>" : ""}`;
    if (!r.options) return `<p class="cp-gift">${esc(rewardGain(r))}</p>${from}`;
    const order = r.options.map((o, k) => [r.order?.[k] ?? k, o, k]).sort((a, b) => a[0] - b[0]), mine = app.me.quests[r.id]; // the numbers the game writes on the tree
    return `<div class="ptip cp-pick" role="group" aria-label="${esc(r.who)}">${order.map(([at, o, k]) => `<button class="opt${mine === k ? " on" : ""}" data-act="ps-option" data-v="${value({ reward: r.id, value: mine === k ? false : k })}" aria-pressed="${mine === k}"><i>${at + 1}</i><span>${o.map(esc).join("<br>")}</span></button>`).join("")}</div>${from}`;
  },
  // One place of the road, or a reward the road does not mention
  step({ title, note = [], text, reward, id, done, next, here }) {
    const name = `step-${esc(reward?.id ?? id)}`, tick = reward?.options ? `<i class="cp-dot" aria-hidden="true"></i>`
      : `<input class="cp-dot" type="checkbox" id="${name}" ${reward ? `data-reward-check="${reward.id}"` : `data-step="${esc(id)}"`}${done ? " checked" : ""}>`;
    const head = `${esc(title)}${note.length ? ` <small>${note.join(", ")}</small>` : ""}${here ? ` <small class="cp-here">you are here</small>` : ""}`;
    return `<li class="cp-step${done ? " done" : ""}${next ? " next" : ""}${reward ? " prized" : ""}">${tick}<div><h3>${reward?.options ? head : `<label for="${name}">${head}</label>`}</h3><p>${esc(text)}</p>${reward ? this.gift(reward) : ""}</div></li>`;
  },

  acts(now) {
    return `<h3 class="ghead">All the acts</h3><ul class="cp-acts">${this.data.acts.map(a => {
      const n = a.steps.filter(this.done).length;
      return `<li><button data-act="road-act" data-v="${a.act}" aria-current="${a === now}"><b>Act ${a.act}</b><small class="${n === a.steps.length ? "all" : ""}">${n} of ${a.steps.length} done</small></button></li>`;
    }).join("")}</ul>`;
  },
  about(a) {
    const gone = a.build?.gone ?? [];
    return `<h3 class="ghead">Focus on this first</h3><dl class="cp-focus">${a.focus.map(f => `<dt>${esc(f.what)}</dt><dd>${esc(f.why)}</dd>`).join("")}</dl>
      <h3 class="ghead">Last boss: ${esc(a.boss.name)}</h3><p>${esc(a.boss.tip)}</p>
      ${gone.length ? `<h3 class="ghead">Gems you can put away</h3><p>${gone.map(esc).join(", ")}</p>` : ""}${this.acts(a)}`;
  },
  path(a) {
    const next = a.steps.find(s => !this.done(s) && !s.optional), here = a.steps.find(s => s.area === app.live?.scene && !this.done(s)) ?? a.steps.find(s => s.area === app.live?.scene);
    return `<ol class="cp-road">${a.steps.map(s => this.step({ title: s.area, note: [s.level && `level ${s.level}`, s.optional && "optional", s === next && "next"].filter(Boolean), text: s.do, reward: s.reward && this.reward(s.reward), id: s.id, done: this.done(s), next: s === next, here: s === here })).join("")}</ol>`;
  },
  gifts(a) {
    const listed = new Set(this.data.acts.flatMap(x => x.steps.map(s => s.reward))), all = app.me.rewards, left = all.filter(r => !this.got(r)), points = left.reduce((n, r) => n + (r.points ?? 0), 0);
    const here = all.filter(r => r.act === a?.act), rest = (a ? here : all).filter(r => !listed.has(r.id));
    const line = r => r.options ? this.got(r) ? r.options[app.me.quests[r.id]].join(", ") : "One of several" : rewardGain(r);
    return `<p>${left.length ? `${plural(left.length, "permanent reward")} left in the campaign${points ? `, with ${plural(points, "passive point")}` : ""}.` : "You have every permanent reward."}</p>
      <ul class="cp-gifts">${here.map(r => `<li class="${this.got(r) ? "done" : ""}"><b>${esc(line(r))}</b><small>${esc(r.who === r.area ? r.who : `${r.who}, ${r.area}`)}${this.got(r) ? ", taken" : ""}</small></li>`).join("")}</ul>
      ${rest.length ? `<h3 class="ghead">Not on the road</h3><ul class="cp-road">${rest.map(r => this.step({ title: r.who, text: r.area, reward: r, done: this.got(r) })).join("")}</ul>` : ""}
      <p><a class="gbtn" href="#passives">See them on the tree</a></p>`;
  },

  draw() {
    if (!$("cp-road") || !this.data) return;
    if (!this.data.acts.length) {
      $("cp-road").innerHTML = "<p>The campaign of this league is not described yet. Everything else works, and it will come with an update of Exulux.</p>";
      $("cp-about").innerHTML = ""; $("cp-gifts").innerHTML = this.gifts(); return;
    }
    const a = this.act();
    $("cp-act").textContent = `Act ${this.roman(a.act)}`;
    $("cp-levels").innerHTML = `Levels ${a.levels[0]} to ${a.levels[1]}<br>${a.penalty ? `${String(a.penalty).replace("-", "−")}% to elemental resistances` : "No resistance penalty yet"}`;
    $("cp-count").textContent = `${a.steps.filter(this.done).length} of ${a.steps.length} done`;
    $("cp-about").innerHTML = this.about(a); $("cp-road").innerHTML = this.path(a); $("cp-gifts").innerHTML = this.gifts(a);
  },
};

views.campaign = {
  wide: true,
  html: () => `<h1 class="away">Campaign</h1>
    <section class="win cp-side"><h2 class="win-title" id="cp-act">Campaign</h2><p class="win-sub" id="cp-levels"></p><div class="win-body" id="cp-about"></div></section>
    <section class="win cp-main middle"><h2 class="win-title">Where to go</h2><p class="win-sub" id="cp-count"></p><div class="win-body" id="cp-road"><p class="loading">Reading the campaign</p></div></section>
    <section class="win cp-side"><h2 class="win-title">For good</h2><div class="win-body" id="cp-gifts"></div></section>`,
  async show() {
    if (road.who !== app.me.id) { road.who = app.me.id; road.data = null; }
    goal.reset(); road.draw(); // what we already have, while the rest is calculated
    try {
      const data = await read("road");
      if (road.who !== app.me?.id) return;
      road.data = data;
      const focus = document.activeElement?.id;
      road.draw();
      if (focus) $(focus)?.focus({ preventScroll: true });
    } catch (e) { say(e.message, true); }
  },
};
actions["road-act"] = act => {
  goal.act = act; goal.picked = true; road.draw();
  for (const id of ["cp-about", "cp-road", "cp-gifts"]) $(id).scrollTop = 0;
};
document.addEventListener("change", async e => {
  const { rewardCheck, step: id } = e.target.dataset;
  if (rewardCheck) change("quest", { reward: rewardCheck, value: e.target.checked });
  if (!id) return;
  const done = e.target.checked, focus = e.target.id;
  road.data.done = done ? [...road.data.done, id] : road.data.done.filter(x => x !== id);
  road.draw(); $(focus)?.focus({ preventScroll: true });
  try { await send("step", { step: id, done }); } catch (x) { say(x.message, true); }
});
