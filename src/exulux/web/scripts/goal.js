// The build to follow, as it should be at the end of each act. One act is chosen for the whole application:
// the Campaign, Passives, Gems and Gear pages all show the same one.
const goal = {
  // act: number, 0 for the complete build, null until we know. picked: the player chose it, so every page follows
  act: null, picked: false, who: null, data: new Map(),

  follows: () => app.me.plan || app.me.target,
  words: act => act ? `by the end of act ${act}` : "in the complete build",
  // The act of the character's level. Past the campaign: the complete build
  mine: () => app.over.acts.find(a => app.me.level <= a.levels[1])?.act ?? 0,

  reset() {
    const key = `${app.me.id} ${app.me.target?.key ?? ""}`;
    if (this.who !== key) { this.who = key; this.act = null; this.picked = false; this.data.clear(); this.editing.clear(); }
    if (app.me.plan) this.data.clear(); // a planned build can have changed since
  },
  async load() {
    this.reset();
    this.act ??= this.mine();
    if (!this.follows()) return null;
    const act = this.act, who = this.who;
    if (!this.data.has(act)) {
      const found = await request(`goal?id=${app.me.id}&act=${act}`);
      if (who !== this.who) return null;
      Object.assign(B.gems, found.gems);
      this.data.set(act, found);
    }
    return act === this.act ? this.data.get(act) : null;
  },

  tabs(now) { // now: label of a first choice that is not an act
    if (!app.over.acts.length) return "";
    const tab = (v, label, note) => `<button data-act="goal-act" data-v="${value(v)}" aria-pressed="${v === (now && plan.act === null ? "now" : this.act)}"><b>${label}</b>${note ? `<small>${note}</small>` : ""}</button>`;
    return `<div class="act-tabs goal-tabs" role="group" aria-label="Part of the build">${now ? tab("now", now) : ""}${app.over.acts.map(a => tab(a.act, `Act ${a.act}`, `Level ${a.levels[1]}`)).join("")}${
      tab(0, "Final", this.level() ? `Level ${this.level()}` : "")}</div>`;
  },
  level: () => app.me.plan ? app.me.level : app.me.target?.level,

  // --- Gear page: the gear to aim for, next to what the character wears ---
  item: slot => goal.data.get(goal.act)?.stage.items.find(i => i.slot === slot),
  own: slot => app.me.plan ? null : equipment.find(slot),
  range: m => m.affixes?.length === 1 ? ranged(m.affixes[0].range) : m.line,

  stats(g) {
    const row = ([key, label, unit = ""]) => {
      const want = g.stage.stats[key] ?? 0, have = app.me.stage.stats[key] ?? 0;
      return want || have ? `<tr><th scope="row">${label}</th><td>${fmt(want)}${unit}</td>${app.me.plan ? "" : `<td class="${have >= want ? "up" : "down"}">${fmt(have)}${unit}</td>`}</tr>` : "";
    };
    return `<table class="goal-stats"><thead><tr><th scope="col">Important numbers</th><th scope="col">Aim for</th>${app.me.plan ? "" : "<th scope=\"col\">You have</th>"}</tr></thead><tbody>${[["Life", "Life"], ["EnergyShield", "Energy Shield"],
      ["FireResist", "Fire resistance", "%"], ["ColdResist", "Cold resistance", "%"], ["LightningResist", "Lightning resistance", "%"], ["ChaosResist", "Chaos resistance", "%"],
      ["Armour", "Armour"], ["Evasion", "Evasion"], ["TotalEHP", "Effective hit pool"], ["CombinedDPS", "Damage per second"]].map(row).join("")}</tbody></table>
      ${g.act ? `<p class="hint wide">Resistances count a campaign penalty of ${g.penalty}%. Only the one of act 5 was checked in game.</p>` : ""}${counted()}`;
  },

  piece(i) {
    const mine = this.own(i.slot), label = equipment.label(i.slot), runes = i.sockets?.runes.filter(r => r !== "None") ?? [];
    return `<li><button class="pic" data-act="find-slot" data-v="${value(i.slot)}" aria-label="${esc(label)}, only this slot">${i.art ? `<img src="${ASSETS}/items/${esc(i.art)}" alt="">` : ""}</button>
      <div><h3>${esc(label)}</h3><p class="base"><b class="${i.rarity}">${esc(i.rarity === "UNIQUE" ? itemName(i) : i.base)}</b>${i.level > 1 ? `<small>level ${i.level}</small>` : ""}</p>
      ${equipment.defences(i, true)}${i.implicits.length > (i.runeLines ?? 0) ? `<ul class="goal-fixed">${i.implicits.slice(i.runeLines ?? 0).map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${i.mods.length ? `<ul class="goal-mods">${i.mods.map(m => `<li class="mod">${esc(this.range(m))}</li>`).join("")}</ul>` : ""}
      ${runes.length ? `<p class="runes">${[...new Set(runes)].map(r => `${i.sockets.art?.[r] ? `<img src="${ASSETS}/items/${esc(i.sockets.art[r])}" alt="">` : ""}${esc(r)}${runes.filter(x => x === r).length > 1 ? " ×2" : ""}`).join(" ")}</p>` : ""}
      ${i.trade ? `<p><a class="link" href="${esc(i.trade)}" target="_blank" rel="noopener">Search the trade site</a></p>` : ""}
      ${i.slot.startsWith("Jewel ") ? `<p>${act("goal-socket", "Show the socket on the tree", +i.slot.slice(6), "link")}</p>` : ""}
      ${app.me.plan ? "" : `<p class="worn">${mine ? `You wear <b class="${mine.rarity}">${esc(itemName(mine))}</b>` : "You wear nothing here yet."} ${act("goal-found", mine ? "Replace it" : "Add what I found", i.slot, "link")}</p>`}<div data-instead="${esc(i.slot)}"></div></div></li>`;
  },

  // What can take the place of the item to aim for: uniques as good as the rare, or a rare when the build has a unique
  gains: x => [["dps", "damage"], ["ehp", "survival"], ["speed", "movement speed"]].map(([k, label]) => [Math.round((x[k] ?? 0) * 100), label]).filter(([n]) => n)
    .map(([n, label]) => `<span class="${n > 0 ? "up" : "down"}">${n > 0 ? "+" : "\u2212"}${Math.abs(n)}% ${label}</span>`).join(" "),
  instead(slot, u) {
    const mods = lines => `<ul class="goal-mods">${lines.map(l => `<li class="mod">${esc(l)}</li>`).join("")}</ul>`;
    const rare = u.rares[slot];
    return (u.uniques[slot] ?? []).map(x => fold(`unique ${x.name}`, `Or <b class="UNIQUE">${esc(x.name)}</b>`, `${mods(x.lines)}
        ${x.uncounted.length ? `<p class="hint">Path of Building does not count: ${esc(x.uncounted.join(". "))}.</p>` : ""}`)
        + `<p class="gains">${this.gains(x)} <small>${esc([x.base, x.level > 1 ? `level ${x.level}` : "", x.fresh ? "new this league" : "", x.source ?? ""].filter(Boolean).join(", "))}</small></p>`).join("")
      + (rare?.lines.length ? fold(`rare ${slot}`, `Or a rare <b class="RARE">${esc(rare.base)}</b>`, mods(rare.lines)) + `<p class="gains">${this.gains(rare)}</p>` : "");
  },
  async showInstead() {
    const act = this.act, u = await request(`goal-uniques?id=${app.me.id}&act=${act}`).catch(() => null); // the gear stays useful without it
    if (!u || act !== this.act) return;
    for (const box of document.querySelectorAll("[data-instead]")) box.innerHTML = this.instead(box.dataset.instead, u);
  },

  // Skills worth trying besides the build. They are never part of what the build asks for
  KINDS: { speed: "To move faster", bosses: "For bosses", safety: "To stay alive" },
  extra(x, e) {
    const more = [["Str", "Strength"], ["Dex", "Dexterity"], ["Int", "Intelligence"]].filter(([k]) => x.lacks[k]).map(([k, n]) => `${x.lacks[k]} more ${n}`);
    const notes = [
      x.swap ? `Put ${x.weapon === "Shield" ? "any one-handed weapon and a Shield" : `any ${x.weapon}`} in your second weapon set, and tick only Weapon Set II for this skill in the skill panel: the game swaps by itself.` : "",
      x.holds.length ? `It takes the place of the ${x.holds.join(" and ")} the build has there.` : "",
      x.swap && e.spirit.length ? "The Spirit of your main weapon does not count while you hold the other set." : "",
      x.spirit ? `Reserves ${x.spirit} Spirit, which this build has left.` : "",
      x.key && e.keys[1] && e.keys[0] >= e.keys[1] ? `Your ${e.keys[1]} keys are all used: it takes the place of another skill.` : "",
      more.length ? `You need ${more.join(" and ")}.` : ""].filter(Boolean);
    return `<li><button data-gem="${esc(x.skill)}">${gemPicture(x.skill)}<span><b>${esc(x.skill)}</b><small>${this.KINDS[x.for]}${x.level > 1 ? `, from level ${x.level}` : ""}</small></span></button>
      <p>${x.dps ? `${this.gains({ dps: x.dps })}. ` : ""}${esc(x.why)} ${esc(x.how)}</p>${notes.length ? `<p class="hint">${esc(notes.join(" "))}</p>` : ""}</li>`;
  },
  async showExtras() {
    const act = this.act, e = await request(`extras?id=${app.me.id}&act=${act}`).catch(() => null);
    if (!e || act !== this.act || !$("extras")) return;
    Object.assign(B.gems, e.gems);
    $("extras").innerHTML = e.extras.length ? `<h3>Outside the build</h3><p class="hint wide">Ideas to try. The build works without them, and its numbers do not count them.</p><ul class="road-gems goal-gems">${e.extras.map(x => this.extra(x, e)).join("")}</ul>` : "";
  },

  gear(g) {
    const order = [...equipment.SLOTS.map(s => s[1]), ...g.stage.items.map(i => i.slot).filter(s => s.startsWith("Jewel "))];
    const all = order.map(s => g.stage.items.find(i => i.slot === s)).filter(Boolean), some = finder.slot ? all.filter(i => i.slot === finder.slot) : all;
    const focus = app.over.acts.find(a => a.act === g.act)?.focus ?? [];
    const small = i => /^(Flask|Charm) /.test(i.slot), list = l => `<ul class="goal-gear">${l.map(i => this.piece(i)).join("")}</ul>`;
    return `${finder.slot ? "" : `<div class="goal-top"><div>${this.stats(g)}</div>${focus.length ? `<div><h3>Focus on this first</h3><dl class="focus">${focus.map(f => `<dt>${esc(f.what)}</dt><dd>${esc(f.why)}</dd>`).join("")}</dl></div>` : ""}</div>`}
      ${some.length ? list(some.filter(i => finder.slot || !small(i))) + (!finder.slot && some.some(small) ? fold("small-gear", "Flasks and charms", list(some.filter(small))) : "") : `<p>${esc(g.name)} has nothing in this slot by then.</p>`}
      <p class="hint wide">These items are examples to aim for, not exact drops. Look for these modifiers on your finds: an item with two or three of them is already good. The ranges are those of the tier to aim for at level ${g.level}.</p>`;
  },

  async showGear(box) {
    box.innerHTML = `${finder.head()}${this.follows() ? this.tabs() : ""}<div id="goal-gear"><p class="loading">Preparing the gear of this act</p></div>`;
    if (!this.follows()) { $("goal-gear").innerHTML = `<p class="wide">Aim for a build, and this page shows the gear to have at the end of each act, even before you own anything.</p><p><a class="button" href="#builds">Choose a build</a></p>`; return; }
    try {
      const g = await this.load();
      if (g && $("goal-gear")) {
        box.innerHTML = `${finder.head()}${this.tabs()}<div id="goal-gear">${this.gear(g)}</div>${finder.slot ? "" : `<section class="loot" id="vendor"></section><section class="loot" id="loot"></section>`}`; finder.slots();
        this.showInstead();
        if (!finder.slot) { fill("vendor", "vendor-search", r => this.vendor(r)); fill("loot", "filters", list => this.loot(list)); }
      }
    } catch (e) { if ($("goal-gear")) $("goal-gear").innerHTML = `<p class="down">${esc(e.message)}</p>`; }
  },

  // The jewel the build puts in a socket of the tree, at the end of an act
  jewel(id, act, card = false) {
    const g = this.data.get(act);
    if (!g) return `<p class="hint">Reading the jewel for this socket</p>`;
    const i = g.stage.items.find(x => x.slot === `Jewel ${id}`);
    if (!i) {
      const from = app.over.drops?.jewels?.[0]?.[0];
      return `<p class="hint">${from ? `Jewels drop from level ${from} areas. Take the socket now, and put a jewel in it when you find one.` : "The build puts no jewel here yet."}</p>`;
    }
    return `<div class="jewel-in"><p>Put in it: <b class="${i.rarity}">${esc(i.rarity === "UNIQUE" ? itemName(i) : `${i.base}, rare`)}</b></p>
      ${i.mods.length ? `<ul class="goal-mods">${i.mods.map(m => `<li class="mod">${esc(this.range(m))}</li>`).join("")}</ul>` : ""}
      <p class="hint">Two of these modifiers already make it good.${card ? "" : " The gain above counts this jewel."}${i.trade ? ` <a class="link" href="${esc(i.trade)}" target="_blank" rel="noopener">Search the trade site</a>` : ""}</p></div>`;
  },

  // Text for the search box of vendors and the stash: lights up the items with a modifier the build wants
  vendor: r => r.searches.length ? fold("vendor", "Vendor search", `<p class="wide">Paste it in the search box of a vendor or of your stash: the magic and rare items of the right kind with a modifier this build wants${r.act ? ` by the end of act ${r.act}` : ""} light up. The rest stays dark.</p>
    ${r.searches.map(x => `<div class="vendor-search"><p><b>${esc(x.label)}</b></p><p class="row"><input readonly value="${esc(x.text)}" aria-label="Search text for ${esc(x.label.toLowerCase())}">${act("copy", "Copy", x.text)}</p>
      ${x.missed.length ? `<p class="hint wide">Left out to fit in the box: ${esc(x.missed.join(", ").replaceAll("#", "N"))}.</p>` : ""}</div>`).join("")}
    <p class="hint wide">It looks for the kind of modifier, not its value: check the roll on the item. In game, the box takes 250 characters.</p>`) : "",

  // Loot filter of the whole build, saved in the game's folder
  loot: list => fold("loot", "Loot filter", `<p class="wide">Exulux can save a filter named Exulux that makes the bases and runes of this page stand out, act by act, then keeps the filter you use now for everything else. In game: Options, Game, Item Filter, then choose Exulux.</p>
    <form data-form="loot" class="fields"><label>Then keep <select name="base">${options([...list.map(f => [f.id, f.name]), ["", "Nothing else: the game shows the rest as usual"]], list[0]?.id ?? "")}</select></label>
    <p><button class="button">Save the loot filter</button></p></form>
    <p class="hint wide">Filters chosen on the website are only here once the game has downloaded them. Save again after you change your build or your filter.</p>`),

  // --- Gems page ---
  // The guide fills the character: each gem is taken, or taken out, on its own. First the skill, then its supports
  editing: new Set(), // finished skills whose gems are shown one by one again
  step: (does, act, skill, support) => `<button class="link" data-act="${act}" data-v="${value({ skill, support })}" aria-label="${does}: ${esc(support ?? skill)}">${does}</button>`,
  give(list, skill, support) {
    const mine = list.find(s => s.name === skill);
    if (!support) { if (!mine) list.push({ name: skill, level: null, supports: [] }); return; }
    if (!mine || mine.supports.includes(support)) return;
    const wanted = this.data.get(this.act).skills.find(s => s.name === skill).supports, family = bank.byName.get(support)?.family;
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
  // Saves the change, and makes it in the gems being tried below too
  fill(skill, how, done) {
    const list = app.me.skills.map(s => ({ ...s, supports: [...s.supports] })), out = how(list);
    bench.follow = { skill, how };
    return change("skills", { skills: list }, `${done}${out ? `, in the place of ${out}` : ""}`).finally(() => { bench.follow = null; });
  },
  gemRows(g) {
    const have = new Map(app.me.skills.map(s => [s.name, s]));
    return g.skills.map(s => {
      const mine = have.get(s.name), missing = s.supports.filter(x => !mine?.supports.includes(x));
      const note = (s.from > 1 ? `<small>from level ${s.from}${s.key ? "" : ", no key needed"}</small>` : s.key ? "" : "<small>no key needed</small>") + (app.me.plan ? "" : !mine ? "<small class=\"down\">to get</small>" : missing.length ? `<small class="down">${plural(missing.length, "support")} to add</small>` : "<small class=\"up\">ready</small>");
      const mineToo = !app.me.plan && mine, open = mineToo && (missing.length || this.editing.has(s.name));
      const line = x => `<li><button data-gem="${esc(x)}">${gemPicture(x)}<span>${esc(x)}</span></button>${missing.includes(x) ? this.step("I have it", "have-gem", s.name, x) : this.step("Take out", "drop-gem", s.name, x)}</li>`;
      return `<li><button data-gem="${esc(s.name)}">${gemPicture(s.name)}<span><b>${esc(s.name)}</b>${note}</span></button>
        ${app.me.plan ? "" : `<p class="have">${!mine ? this.step("I have it", "have-gem", s.name) : open ? this.step("Take out", "drop-gem", s.name) : this.step("Change", "edit-gem", s.name)}</p>`}
        ${!s.supports.length ? "" : open ? `<ul class="to-get">${s.supports.map(line).join("")}</ul>`
          : `<p class="with">${s.supports.map(x => `<button data-gem="${esc(x)}" aria-label="${esc(x)}"${!app.me.plan && missing.includes(x) ? " class=\"missing\"" : ""}>${gemPicture(x)}</button>`).join("")}</p>`}</li>`;
    }).join("");
  },
  // What can be found by then. The orb names follow the number of sockets
  ORBS: { 3: "Lesser", 4: "Greater", 5: "Perfect" },
  limits(l) {
    if (!l) return "";
    const orb = this.ORBS[l.sockets], at = app.over.drops.supportSockets?.find(([, n]) => n === l.sockets)?.[0];
    return `<p class="wide">Supports go up to level ${l.tier} in this act. ${orb ? `${l.others < l.sockets ? "Your main skill" : "Each skill"} can have ${l.sockets} of them with a ${orb} Jeweller's Orb, which drops from level ${at} areas. ${l.others < l.sockets ? `Count on ${l.others} for the others.` : ""}`
      : `Every skill has ${l.sockets} support sockets, and nothing adds a third one yet.`}</p>`;
  },
  // How far skill gems go by then, and what quality is worth on the main skill
  growth(g) {
    const l = g.gemLevel, q = g.quality, pct = Math.round((q?.gain ?? 0) * 100);
    return `${l ? `<p class="wide">Skill gems go up to level ${l.level}${g.act ? " in this act" : ""}: an Uncut Skill Gem of level ${l.level} ${l.from ? `drops from level ${l.from} areas` : "comes from maps"}. Use it on your main skill first.</p>` : ""}${
      q && pct >= 1 ? `<p class="wide">20% quality on ${esc(q.skill)} adds ${pct}% damage. Each Gemcutter's Prism gives it quality.</p>` : ""}`;
  },
  // Skills you press need a key of the skill bar. Persistent ones are switched on in the skill panel
  keys(g) {
    const n = g.skills.filter(s => s.key).length;
    return g.keys && n > g.keys ? `<p class="down">${n} skills to press, for ${g.keys} keys: keep the first ${g.keys} on your bar.</p>` : "";
  },
  lacks(g) {
    const list = [["Str", "Strength"], ["Dex", "Dexterity"], ["Int", "Intelligence"]].map(([k, n]) => [n, (g.needs[k]?.[1] ?? 0) - (g.needs[k]?.[0] ?? 0)]).filter(([, n]) => n > 0);
    return list.length ? `<p class="down">You will need ${list.map(([name, n]) => `${fmt(n)} more ${name}`).join(" and ")} for all of these. Look for it on a ring or an amulet, or leave the last gem for later.</p>` : "";
  },
  // --- How to play: steps written in the planned build. A step that starts with "Skill name:" only shows
  // in the acts that have that skill, so one text follows the build from act 1 to the end ---
  FIGHTS: [["packs", "Packs of monsters"], ["rares", "Rare monsters"], ["bosses", "Bosses"], ["danger", "When it goes wrong"]],
  steps(g, text) {
    const now = new Set(g.skills.map(s => s.name)), named = new Set(g.named);
    return text.split("\n").map(l => l.trim()).filter(Boolean).map(line => {
      const m = line.match(/^([^:]{2,60}):\s*(.+)$/), skill = m && named.has(m[1].trim()) ? m[1].trim() : null;
      if (skill && !now.has(skill)) return "";
      return skill ? `<li><button data-gem="${esc(skill)}" aria-label="${esc(skill)}">${gemPicture(skill)}</button><p><b>${esc(skill)}</b>${esc(m[2])}</p></li>`
        : `<li><span></span><p>${esc(line)}</p></li>`;
    }).join("");
  },
  play(g) {
    const parts = this.FIGHTS.map(([k, label]) => [label, this.steps(g, g.play[k] ?? "")]).filter(([, s]) => s);
    const edit = app.me.plan ? `<p class="row">${act("play-edit", parts.length ? "Change how to play" : "Write how to play")}</p>` : "";
    if (!parts.length) return app.me.plan ? `<div class="play" id="play"><h3>How to play</h3><p class="wide">Say which skill to press, in which order, against packs, rare monsters and bosses. Every act shows the steps of its own skills.</p>${edit}</div>` : "";
    return `<div class="play" id="play"><h3>How to play${g.act ? " in this act" : ""}</h3><div class="fights">${parts.map(([label, s]) => `<section><h4>${label}</h4><ol>${s}</ol></section>`).join("")}</div>${edit}</div>`;
  },
  playForm(g) {
    return `<form data-form="play" class="fields play-form"><h3>How to play</h3>
      <p class="wide">One step per line, in the order you press them. Start a line with the name of a skill and a colon, as in <q>${esc(g.named[0] ?? "Skill")}: when the monster glows</q>: the acts without that skill leave the line out.</p>
      ${this.FIGHTS.map(([k, label]) => `<label>${label}<textarea name="${k}" rows="5" maxlength="4000">${esc(g.play[k] ?? "")}</textarea></label>`).join("")}
      <p class="row"><button class="button">Save how to play</button>${act("play-cancel", "Cancel")}</p></form>`;
  },
  async showGems() {
    const box = $("goal-gems");
    if (!box) return;
    if (!this.follows()) { box.innerHTML = ""; return; }
    const head = () => `<h2>Gems to have ${this.words(this.act)}</h2>${this.tabs()}`;
    this.reset(); this.act ??= this.mine();
    if (!this.data.has(this.act)) box.innerHTML = `${head()}<p class="loading">Reading the gems of this act</p>`;
    try {
      const g = await this.load();
      if (!g || !$("goal-gems")) return;
      const same = JSON.stringify(g.skills.map(s => [s.name, s.supports])) === JSON.stringify(app.me.skills.map(s => [s.name, s.supports]));
      box.innerHTML = `${head()}${this.limits(g.limits)}${this.growth(g)}${this.keys(g)}${this.lacks(g)}${app.me.plan ? "" : `<p class="hint wide">Say what you have here, and it goes on your character.</p>`}<ul class="road-gems goal-gems">${this.gemRows(g)}</ul>${app.me.plan || same ? "" : `<p class="row">${act("goal-gems", "I have all of these")}<small>This replaces the gems of your character.</small></p>`}${this.play(g)}<div id="extras"></div>`;
      this.showExtras();
    } catch (e) { box.innerHTML = `${head()}<p class="down">${esc(e.message)}</p>`; }
  },
};
actions["goal-act"] = async act => {
  if (act === "now") { goal.picked = false; plan.act = null; await plan.load(); }
  else {
    goal.act = act; goal.picked = true;
    if (app.view === "passives") await plan.showAct(act);
    if (app.view === "gems") await goal.showGems();
    if (app.view === "gear") await goal.showGear($("finder-panel"));
  }
  document.querySelector(`[data-act="goal-act"][data-v='${JSON.stringify(act)}']`)?.focus({ preventScroll: true });
};
actions["play-edit"] = () => {
  const g = goal.data.get(goal.act);
  $("play").outerHTML = goal.playForm(g);
  document.querySelector(".play-form textarea")?.focus();
};
actions["play-cancel"] = () => goal.showGems();
actions.play = async (v, form) => {
  const d = new FormData(form);
  try {
    await send("play", { play: Object.fromEntries(goal.FIGHTS.map(([k]) => [k, d.get(k) ?? ""])) });
    goal.data.clear();
    await goal.showGems();
    say("Saved how to play");
  } catch (e) { say(e.message, true); }
};
actions["goal-found"] = slot => look(() => { finder.slot = slot; finder.mode = "paste"; finder.view = "list"; finder.slots(); });
actions["have-gem"] = ({ skill, support }) => goal.fill(skill, list => goal.give(list, skill, support), `You have ${support ?? skill}`);
actions["drop-gem"] = ({ skill, support }) => goal.fill(skill, list => goal.remove(list, skill, support), `${support ?? skill} taken out`);
actions["edit-gem"] = ({ skill }) => { goal.editing.add(skill); return goal.showGems(); };
actions["goal-gems"] = () => change("skills", { skills: goal.data.get(goal.act).skills }, "These gems are now on your character");

// Opens the passive tree on a jewel socket
actions["goal-socket"] = async id => {
  location.hash = "#passives";
  for (let i = 0; i < 50 && !$("tree-view"); i++) await new Promise(r => setTimeout(r, 100));
  if ($("tree-view")) tree.goTo(id);
};

actions.loot = async (v, form) => {
  document.body.setAttribute("aria-busy", "true");
  say("Saving the loot filter: Exulux prepares the gear of every act");
  try {
    const done = await send("loot-filter", { base: new FormData(form).get("base") });
    say(`Saved ${done.path}. Choose Exulux in the game's options.`);
  } catch (e) { say(e.message, true); }
  finally { document.body.removeAttribute("aria-busy"); }
};


actions.copy = async (text, button) => {
  try { await navigator.clipboard.writeText(text); say("Copied. Paste it in the game with Ctrl+V."); }
  catch { button.previousElementSibling?.select(); say("Select the text and copy it with Ctrl+C.", true); }
};
