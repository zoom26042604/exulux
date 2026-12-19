// « Now » : quoi faire maintenant. Passifs, gemmes, équipement, et ce que le jeu vient d'annoncer.
const rewardGain = r => r.points ? `${plural(r.points, "passive point")}` : (r.mods ?? []).join(", ") || r.options.map(o => o.join(" and ")).join(", or ");

const live = {
  html() {
    const l = app.live;
    if (!l || app.me.plan) return "";
    if (!l.on) return `<h2>Follow my game</h2><p>The companion can read the game's own log file to see your zone, your level and the passives you take. You confirm every change. It never touches the game, and it skips the chat.</p>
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

  // Ne redessine que si quelque chose a changé, pour ne pas fermer un choix en cours
  async update() {
    if (!app.me || app.me.plan || document.hidden) return;
    try {
      const now = await read("live");
      if (JSON.stringify(now) === JSON.stringify(app.live)) return;
      app.live = now;
      if ($("live")) $("live").innerHTML = this.html();
      $("zone").textContent = now.scene ? `In ${now.scene}` : "";
    } catch { /* le prochain essai dira si le compagnon est arrêté */ }
  },
};

const step = (s, i, all, free) => {
  const cost = s.path.length, before = all.slice(0, i + 1).reduce((n, x) => n + x.path.length, 0);
  const nodes = all.slice(0, i + 1).flatMap(x => x.path.map(n => n.sid));
  return `<li class="${before <= free ? "ready" : ""}"><button class="step" data-node="${s.id}">${s.icon ? `<img src="${icon(s.icon)}" alt="" width="64" height="64">` : "<i></i>"}
    <span><b>${esc(s.name)}</b><small>${plural(cost, "point")}${cost > 1 ? `, through ${esc([...new Set(s.path.slice(0, -1).map(n => n.name))].join(", "))}` : ""}</small></span></button>
    ${effect(s.dps, s.ehp)}${act("take", i && free !== Infinity ? "Take up to here" : "Take", { nodes }, "link")}</li>`;
};

const gemRow = g => {
  const pic = n => `<button data-gem="${esc(n)}">${gemArt(g.cards[n])}<span>${esc(n)}</span></button>`;
  return `<li><h3>${g.new ? "Add" : "Improve"} ${esc(g.skill)}</h3>${g.from > app.me.level ? `<small>The guide adds it at level ${g.from}</small>` : ""}
    <div class="gem-move"><div class="supports">${(g.new ? [g.skill, ...g.add] : g.add).map(pic).join("")}</div>
    ${g.remove.length ? `<p class="hint">Takes the place of ${g.remove.map(esc).join(", ")}</p>` : ""}
    <p class="row">${g.dps != null ? gain(g.dps, `${esc(g.skill)} damage`) || "<small>No damage change that Path of Building can measure</small>" : ""}
      ${act("use-gems", "I have these gems", { name: g.skill, supports: g.supports }, "link")}</p></div></li>`;
};

const noGear = "<p>Your character wears nothing yet. Paste an item from the game on the Gear page and choose “Wear it”.</p>";
const gearRow = g => `<li><div class="gear-head"><h3>${esc(g.slot)}</h3><small class="${g.rarity}">${esc(itemName(g))}</small>${effect(g.dps, g.ehp)}</div>
  <p>${g.rarity === "UNIQUE" ? "Its modifiers never change, so the gain comes from a good rare. Look" : "Look"} for ${g.look.slice(0, 4).map(m => `<span class="mod">${esc(m.lines.join(" and "))}</span>`).join(", ")}.</p></li>`;

const advice = {
  passives(a) {
    const free = app.me.points.free, t = a.target;
    const head = free > 0 ? `You have ${plural(free, "point")} to spend.` : free < 0 ? `Your tree uses ${plural(-free, "point")} more than your level and rewards give. Check your level and the Campaign page.` : "Your next points, best first.";
    if (!t) return `<h2>Next passives</h2><p>Aim for a guide or one of your builds to get a route through the tree.</p><p><a class="button" href="#builds">Choose a build</a></p>${this.nearby(a)}`;
    return `<h2>Next passives</h2><p>${head}</p>
      ${a.route.length ? `<ol class="steps">${a.route.map((s, i) => step(s, i, a.route, free)).join("")}</ol>` : `<p>You have every passive of ${esc(t.label)}. Choose what comes next on the Builds page.</p>`}
      ${a.ascendancy.length ? `<p>Ascendancy passives to take next: ${a.ascendancy.map(n => `<b>${esc(n.name)}</b>`).join(", ")}.</p>` : ""}
      ${a.extra.length ? `<details><summary>${plural(a.extra.length, "passive")} you have that ${esc(t.label)} does not use</summary><p>${a.extra.map(n => esc(n.name)).join(", ")}. Refund them when you need the points.</p></details>` : ""}
      ${this.nearby(a)}`;
  },
  nearby: a => a.nearby.length ? `<details><summary>Strong passives near you, outside the guide</summary><p class="hint">Read the full text before taking one: Path of Building does not weigh every drawback.</p>
    <ol class="steps">${a.nearby.map(s => step(s, 0, [s], Infinity)).join("")}</ol></details>` : "",
  gems: a => !a.target ? "" : `<h2>Skill gems</h2>${a.gems.length ? `<ul class="gem-list">${[...a.gems].sort((x, y) => Math.max(x.from, app.me.level) - Math.max(y.from, app.me.level)).map(gemRow).join("")}</ul>` : `<p>Your gems match ${esc(a.target.label)}.</p>`}`,
};

views.now = {
  html: () => {
    const t = app.me.target;
    return `<section id="live" class="live"></section>
    ${t ? `<section class="aim"><h2>Aiming for ${esc(t.label)}</h2><p id="progress">${"plan" in t ? `A build of yours, at level ${t.level}.` : `From ${esc(t.title)}, reached around level ${t.level}.`}</p>${t.text ? `<p>${esc(t.text)}</p>` : ""}</section>` : ""}
    <div class="now"><section id="next"><h2>Next passives</h2><p class="loading">Calculating every path</p></section>
      <div><section id="gems"></section><section id="weak"><h2>Gear to replace first</h2><p class="loading">Calculating every slot</p></section></div></div>`;
  },
  async show() {
    $("live").innerHTML = live.html();
    const a = await fill("next", "advice", x => advice.passives(x));
    if (!a || !$("gems")) return;
    // Les conseils contiennent des gemmes que le personnage n'a pas : on ajoute leurs fiches
    for (const g of a.gems) Object.assign(B.gems, g.cards);
    $("gems").innerHTML = advice.gems(a);
    if (a.progress && $("progress")) $("progress").textContent += ` You have ${a.progress.have} of its ${a.progress.all} passives.`;
    state.planned = new Set(a.route.flatMap(s => s.path.map(n => n.id)));
    await fill("weak", "gear", list => `<h2>Gear to replace first</h2>${list.length ? `<ul class="gear-list">${list.slice(0, 3).map(gearRow).join("")}</ul>` : noGear}
      <p><a class="button" href="#gear">${list.length ? "See every slot" : "Add an item"}</a></p>`);
  },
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
