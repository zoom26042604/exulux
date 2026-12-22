// "Character": every number of the character, in the order of the game's own window. Beside it: the goal and what the numbers
// assume on the left, the permanent rewards and the history on the right.
const POOLS = (() => {
  const svg = (box, body, cls = "") => `<svg viewBox="0 0 ${box}" class="${cls}" aria-hidden="true">${body}</svg>`;
  const grad = (id, a, b) => `<linearGradient id="${id}" x2="0" y2="1"><stop stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`;
  const bone = "#cfc4a4";
  return {
    Life: svg("40 40", `${grad("ch-l", "#e9a39a", "#a5313a")}<g fill="url(#ch-l)"><path d="M12 14c-6 3-7 11-2 17 4 5 11 7 17 8 6-4 8-12 5-18-2-5-7-8-11-5-2-3-6-4-9-2z"/><path d="M13 12c-2-3-3-6-2-9l3-1c0 3 1 6 3 9zM19 12c-1-4 0-8 2-10l3 1c-2 3-2 6-1 9zM8 14C5 12 4 9 4 7l3-1c0 3 1 5 4 7z"/></g><path d="M22 18c-1 6 0 12 5 18M21 25c-4 1-7 0-9-3" fill="none" stroke="#4d1217" stroke-width="1.6"/>`),
    EnergyShield: svg("40 40", `${grad("ch-e", "#a6dcdc", "#357f92")}<g fill="url(#ch-e)"><path d="M12 9l8 3 8-3v14c0 6-4 9-8 11-4-2-8-5-8-11z"/><path d="M9 6L4 11l2 5-2 7 5 10 7 5-5-7-2-7zM31 6l5 5-2 5 2 7-5 10-7 5 5-7 2-7zM20 2l3 6-3 1-3-1z"/></g>`),
    Mana: svg("40 40", `${grad("ch-m", "#cfe0ee", "#2f56b5")}<path d="M20 38c-7-2-11-7-11-13 4 0 8 3 11 7 3-4 7-7 11-7 0 6-4 11-11 13z" fill="url(#ch-m)"/><g fill="none" stroke="url(#ch-m)" stroke-width="2.3" stroke-linecap="round"><path d="M20.1 3L20 27M9 8l11 11L31 8M5 17l15 6 15-6M15 5l5 6 5-6M7 12l1 6-4 5M33 12l-1 6 4 5"/></g>`),
    Spirit: svg("40 40", `${grad("ch-s", "#f7d79c", "#cf7e33")}<circle cx="20" cy="20" r="8.5" fill="url(#ch-s)"/><g fill="none" stroke-linecap="round" stroke-width="2.6"><path d="M7 7c4-3 8 0 10 4M23 9c4-5 9-6 12-3" stroke="#e6d9b8"/><path d="M5 34c5 1 8-2 9-6M26 28c2 5 6 7 10 5M9 26c-3 2-5 5-4 8M31 27c4 1 6 3 5 6" stroke="#cf7e33"/></g>`),
    Armour: svg("48 40", `<g fill="${bone}"><path d="M17 5l4 3h6l4-3 3 5-2 5 1 11-9 9-9-9 1-11-2-5z"/><path d="M4 22l3-6 5 5v13l-8 1-2-5zM44 22l-3-6-5 5v13l8 1 2-5z"/></g><path d="M24 9v25M17 16c4 3 10 3 14 0M17 25l7 4 7-4M3 27l9 0M45 27l-9 0" fill="none" stroke="#17140f" stroke-width="1.7"/>`),
    Evasion: svg("44 40", `<g fill="none" stroke="${bone}" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12l2 11" stroke-width="7"/><path d="M21 24l7 5-3 9M20 24l-5 6-9 2" stroke-width="3.8"/><path d="M17 11l-7 5 3 6M22 12l7 5 7-4" stroke-width="3"/><path d="M39 6c2 8-1 14-10 16" stroke-width="2"/></g><circle cx="17" cy="5" r="3.6" fill="${bone}"/>`),
    Block: svg("40 40", `<path d="M20 3c5 3 9 4 14 4 0 14-3 24-14 30C9 31 6 21 6 7c5 0 9-1 14-4z" fill="${bone}"/><path d="M20 7c4 2 7 3 10.500 3.200C30 20 28 28 20 33 12 28 10 20 9.500 10.200 13 10 16 9 20 7z" fill="none" stroke="#17140f" stroke-width="1.6"/><path d="M20 12l2 4v8l-2 5-2-5v-8z" fill="#17140f"/>`),
    Fire: svg("40 40", `<path d="M21 3c2 7 11 12 11 22 0 7-5 12-12 12S8 32 8 25c0-5 3-8 5-12 1 3 1 5 3 6 4-5 6-10 5-16z" fill="${bone}"/><path d="M20 36c-4-1-6-4-5-8 1-3 4-5 5-9 3 4 6 7 5 12-1 3-2 4-5 5z" fill="#1b1712"/><path d="M20 35c-2-2-2-4 0-8 2 4 2 6 0 8z" fill="${bone}"/>`),
    Cold: svg("40 40", `<g stroke="${bone}" stroke-width="2.4" stroke-linecap="round" fill="none">${[0, 45, 90, 135, 180, 225, 270, 315].map(a => `<path transform="rotate(${a} 20 20)" d="M20 17V4${a % 90 ? "" : "M15.500 6l4.500 5 4.500-5"}"/>`).join("")}</g>`),
    Lightning: svg("40 40", `<path d="M25 2L10 22h8l-5 16 17-22h-9z" fill="${bone}"/>`),
    Chaos: svg("40 40", `<path d="M21 21c-1-3 4-3 4 1 0 5-9 6-10-1-1-8 12-11 16-2 4 10-8 18-18 12C3 25 5 10 16 6c7-2 13 0 17 4" fill="none" stroke="${bone}" stroke-width="3.200" stroke-linecap="round"/>`),
  };
})();

const sheet = {
  left: "goal", right: "rewards", who: null,
  HINT: { "Energy Shield": "Takes damage before your Life, and recharges after a moment without damage", "Effective hit pool": "How much damage you can take before you die", Spirit: "Reserved by your persistent skills",
    Presence: "The area around you", "Stun threshold": "The higher it is, the harder you are to stun", "Ailment threshold": "The higher it is, the harder it is to freeze, shock or ignite you" },
  GROUPS: (() => {
    const dec = (x, d = 0) => x.toLocaleString("en-US", { maximumFractionDigits: d }).replace("-", "−"), one = x => dec(x, 1);
    const pc = x => `${one(x)}%`, more = x => `${x >= 1 ? "+" : ""}${one((x - 1) * 100)}%`, sec = x => `${one(x)} s`, metres = x => `${one(x)} m`;
    return [
      ["Life", [["Maximum Life", "Life"], ["Life left after reservation", "LifeUnreserved"], ["Life Recovery per second from Regeneration", "LifeRegenRecovery", one]]],
      ["Energy Shield", [["Maximum Energy Shield", "EnergyShield"], ["Energy Shield Recharge per second", "EnergyShieldRecharge", one], ["Energy Shield Recharge delay", "EnergyShieldRechargeDelay", x => `${dec(x, 2)} s`], ["Ward", "Ward"]]],
      ["Mana", [["Maximum Mana", "Mana"], ["Mana left after reservation", "ManaUnreserved"], ["Mana Recovery per second from Regeneration", "ManaRegenRecovery", one], ["Mana per use of the main skill", "ManaCost"], ["Mana per second for the main skill", "ManaPerSecondCost", one]]],
      ["Defence", [["Effective hit pool", "TotalEHP"], ["Time to die against the boss", "EHPSurvivalTime", sec], ["Armour", "Armour"], ["Physical damage reduction", "PhysicalDamageReduction", pc], ["Evasion Rating", "Evasion"], ["Chance to evade", "EvadeChance", pc],
        ["Chance to deflect", "DeflectChance", pc], ["Damage deflected", "DeflectEffect", pc], ["Block chance", "BlockChance", pc], ["Spell block chance", "SpellBlockChance", pc], ["Stun threshold", "StunThreshold"], ["Chance to avoid stun", "StunAvoidChance", pc], ["Ailment threshold", "AilmentThreshold"]]],
      ["Resistances", ["Fire", "Cold", "Lightning", "Chaos"].flatMap(e => [[`${e} Resistance`, `${e}Resist`, pc], [`Maximum ${e} Resistance`, `${e}ResistMax`, pc]])],
      ["Offence", [["Damage per second", "CombinedDPS"], ["Average damage per use", "AverageDamage"], ["Uses per second", "Speed", x => dec(x, 2)], ["Chance to hit", "HitChance", pc], ["Critical hit chance", "CritChance", pc], ["Critical damage multiplier", "CritMultiplier", x => `×${dec(x, 2)}`],
        ["Poison damage per second", "PoisonDPS"], ["Area radius", "AreaOfEffectRadiusMetres", metres]]],
      ["Charges", [["Maximum Endurance Charges", "EnduranceChargesMax"], ["Maximum Frenzy Charges", "FrenzyChargesMax"], ["Maximum Power Charges", "PowerChargesMax"], ["Rage", "Rage"], ["Maximum Rage", "MaximumRage"]]],
      ["Ailments", [["Freeze duration on you", "SelfFreezeDuration", pc], ["Shock duration on you", "SelfShockDuration", pc], ["Ignite duration on you", "SelfIgniteDuration", pc], ["Chill effect on you", "SelfChillEffect", pc], ["Poison duration on you", "SelfPoisonDuration", pc], ["Bleeding duration on you", "SelfBleedDuration", pc]]],
      ["Miscellaneous", [["Movement speed", "EffectiveMovementSpeedMod", more], ["Spirit", "Spirit"], ["Spirit left", "SpiritUnreserved"], ["Presence radius", "PresenceRadiusMetres", metres], ["Charm slots", "CharmLimit"], ["Item rarity", "EffectiveLootRarityMod", more]]],
    ];
  })(),
  GOAL: [["Life", "Life"], ["EnergyShield", "Energy Shield"], ["FireResist", "Fire resistance", "%"], ["ColdResist", "Cold resistance", "%"], ["LightningResist", "Lightning resistance", "%"], ["ChaosResist", "Chaos resistance", "%"],
    ["Armour", "Armour"], ["Evasion", "Evasion"], ["TotalEHP", "Effective hit pool"], ["CombinedDPS", "Damage per second"]],

  // --- what is shown: the numbers of the character, or those of the build at the chosen act ---
  at: act => aims.acts.get(act), // the build at an act, once read
  mine() { return app.me.plan ? this.at(hud.act())?.stage : app.me.stage; },
  want() { return goal.follows() ? this.at(hud.act())?.stage.stats : null; },
  // No damage at all means it was not measured
  show: (stats, key, format = fmt) => stats?.[key] == null || key === "CombinedDPS" && !stats[key] ? "–" : format(stats[key]),
  both(key, format) {
    const want = !app.me.plan && this.want();
    return this.show(this.mine()?.stats, key, format) + (want && want[key] != null ? ` <small>of ${this.show(want, key, format)}</small>` : "");
  },
  name(label) { const k = Object.keys(this.HINT).find(x => label.includes(x)); return k ? label.replace(k, `<span class="key" title="${this.HINT[k]}">${k}</span>`) : label; },
  end: act => act ? `at the end of act ${act}` : "when complete",
  column: act => act ? `Act ${act}` : "Complete",
  notes: list => list?.length ? fold("left-out", `What these numbers leave out (${list.length})`, `<ul>${list.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`) : "",

  // --- middle ---
  head() {
    const m = app.me, g = this.at(hud.act()), s = this.mine()?.stats;
    const attr = ([k, label]) => {
      const [have, need] = m.plan ? [g?.needs[k]?.[0] ?? s?.[k], g?.needs[k]?.[1]] : [s[k], s["Req" + k]];
      return `<div class="ch-bar ${k}"><dt>${label}</dt><dd>${have == null ? "–" : fmt(have)}${need ? `<small class="${need > have ? "down" : ""}">needs ${fmt(need)}</small>` : ""}</dd></div>`;
    };
    return `<header class="ch-head"><h2>${esc(m.name)}</h2><div class="ch-lines"><p class="ch-bar">Level ${m.plan ? g?.level ?? m.level : m.level} ${esc(stage().ascendancy || m.class)}</p>
        ${goal.follows() ? `<p class="ch-bar">${m.plan ? hud.act() ? `End of act ${hud.act()}` : "Complete build" : `Goal: ${hud.act() ? `act ${hud.act()}` : "the complete build"}`}</p>` : ""}</div>
      ${m.art ? `<div class="ch-face"><img src="${ASSETS}/art/${esc(m.art)}" alt=""></div>` : ""}
      <dl class="ch-lines">${[["Str", "Strength"], ["Dex", "Dexterity"], ["Int", "Intelligence"]].map(attr).join("")}</dl></header>`;
  },
  niche(key, label, unit = "", pic = key) { return `<div class="niche ${pic}">${POOLS[pic]}<span>${label}</span><b>${this.both(key, x => `${fmt(x)}${unit}`)}</b></div>`; },
  resist(e) {
    const max = this.mine()?.stats[`${e}ResistMax`];
    return `<div class="ch-res ${e.toLowerCase()}"><i>${POOLS[e]}</i><p><span>${e}</span><b>${this.show(this.mine()?.stats, `${e}Resist`, x => `${fmt(x)}%`)}</b>${max ? `<small>maximum ${fmt(max)}%</small>` : ""}</p></div>`;
  },
  main() {
    const s = this.mine();
    return `<h1 class="away">Character</h1><div class="win-body ch-body" data-keep="sheet" tabindex="0" role="region" aria-label="Numbers of the character">${this.head()}
      <div class="ch-four">${this.niche("Life", "Life")}${this.niche("EnergyShield", "Energy Shield")}${this.niche("Mana", "Mana")}${this.niche("Spirit", "Spirit")}</div>
      <div class="ch-three">${this.niche("PhysicalDamageReduction", "Armour", "%", "Armour")}${this.niche("EvadeChance", "Evasion", "%", "Evasion")}${this.niche("BlockChance", "Block", "%", "Block")}</div>
      <section class="ch-resists"><h2>Resistances</h2><div>${["Fire", "Cold", "Lightning", "Chaos"].map(e => this.resist(e)).join("")}</div></section>
      <div class="ch-lists" id="all-stats">${s ? "" : "<p class=\"loading\">Reading this act of the build</p>"}${app.me.plan ? "" : this.notes(s?.notes)}
        ${this.GROUPS.map(([title, rows]) => `<h2 class="ghead">${title}${title === "Offence" && s?.mainSkill ? `<small>${esc(s.mainSkill)}</small>` : ""}</h2><dl class="glist">${rows.map(([label, k, f]) => `<div><dt>${this.name(label)}</dt><dd>${this.both(k, f)}</dd></div>`).join("")}</dl>`).join("")}</div></div>`;
  },

  // --- left: the goal, and what the numbers assume ---
  tabs: (side, list, chosen) => `<div class="ch-tabs" role="group" aria-label="What to show">${list.map(([k, label]) => `<button class="gbtn" data-act="sheet-tab" data-v="${value([side, k])}" aria-pressed="${chosen === k}">${label}</button>`).join("")}</div>`,
  file: () => `<a class="gbtn ch-wide" href="/app/files/character.build?id=${app.me.id}" download>Download for the game</a><p class="ch-note">It goes in Documents\\My Games\\Path of Exile 2\\BuildPlanner</p>`,
  counted() {
    const when = app.me.conditions.map(c => app.over.conditions[c]?.toLowerCase()).filter(Boolean);
    return `<p class="ch-note">Counted against ${esc((app.over.enemies[app.me.enemy] ?? "bosses").toLowerCase())}${when.length ? `, when ${esc(when.join(", "))}` : ""}.</p>`;
  },
  goal() {
    const plan = app.me.plan, act = hud.act(), g = this.at(act), gap = this.mine()?.items.find(i => i.missing)?.name;
    if (!goal.follows()) return `<p class="ch-lead">Aim for a build, and this window compares your numbers with those to have at the end of each act.</p><a class="gbtn ch-wide" href="#builds">Choose a build</a>${this.counted()}${this.file()}`;
    if (!g) return `<p class="loading">Reading this act of the build</p>`;
    // A character is compared with the build. A build shows the way from the act before to the end
    const before = plan ? hud.acts()[hud.acts().indexOf(act) - 1] : null, have = plan ? before && this.at(before)?.stage.stats : app.me.stage.stats, want = g.stage.stats, last = plan ? this.at(0)?.stage.stats : want;
    const row = ([k, label, unit = ""]) => {
      const a = have?.[k] ?? 0, b = want[k] ?? 0, wide = x => `${Math.max(0, Math.min(1, last?.[k] > 0 ? x / last[k] : 0)) * 100}%`, format = x => `${fmt(x)}${unit}`;
      return `<tr><th scope="row">${label}</th>${have ? `<td class="${plan ? "" : a >= b ? "up" : "down"}">${this.show(have, k, format)}</td>` : ""}<td>${this.show(want, k, format)}</td></tr>
        <tr class="ch-trough" aria-hidden="true"><td colspan="3"><i>${plan ? `<s style="width:${wide(b)}"></s>` : ""}<u style="width:${wide(a)}"></u></i></td></tr>`;
    };
    return `<p class="ch-lead">What ${plan ? "this build" : esc(app.me.target.name)} has ${this.end(act)}, level ${g.level}.${plan && act ? " The bars fill up at the complete build." : ""}</p>
      <table class="ch-goal"><thead><tr><th scope="col">Important numbers</th>${have ? `<th scope="col">${plan ? this.column(before) : "You have"}</th>` : ""}<th scope="col">${plan ? this.column(act) : "Aim for"}</th></tr></thead><tbody>${this.GOAL.map(row).join("")}</tbody></table>
      ${act ? `<p class="ch-note">The resistances ${plan ? "" : "to aim for "}count the campaign penalty at the end of the act, ${g.penalty}%.</p>` : ""}${this.counted()}
      ${gap ? `<p class="ch-note down">Damage is without ${esc(gap.split(", ")[0])}: Path of Building does not know it yet.</p>` : ""}${plan ? this.notes(g.stage.notes) : ""}${this.file()}`;
  },
  settings() {
    const m = app.me, p = m.points, set = (key, label, list, at) => `<label class="ch-set"><span class="ghead">${label}</span><select id="set-${key}" data-set="${key}">${options(list, at)}</select></label>`;
    return `${set("ascendancy", "Ascendancy", [["", "None yet"], ...m.ascendancies], m.ascendancy)}
      <h3 class="ghead">Level</h3><div class="ch-level"><button class="gbtn" data-act="level" data-v="${m.level - 1}" aria-label="One level less" ${m.level > 1 ? "" : "disabled"}>−</button><b>${m.level}</b><button class="gbtn" data-act="level" data-v="${m.level + 1}" aria-label="One level more" ${m.level < 100 ? "" : "disabled"}>+</button></div>
      <p class="ch-note">${p.spent} of ${p.earned} passive points spent, and ${p.ascendancy} of 8 ascendancy points.</p>
      <h3 class="ghead">Advice favours</h3><div class="ch-stack">${FOCUS.map(([k, t]) => `<button class="gbtn" data-act="sheet-set" data-v="${value({ focus: k })}" aria-pressed="${m.focus === k}">${t}</button>`).join("")}</div>
      ${set("enemy", "Numbers are counted against", Object.entries(app.over.enemies), m.enemy)}
      ${set("penalty", "Resistance penalty from the campaign", [0, -10, -20, -30, -40, -50, -60].map(x => [String(x), `${fmt(x)}%`]), String(m.penalty))}<p class="ch-note">It follows your level, 10% more after each act. Change it if the resistances do not match the ones in the game.</p>
      <h3 class="ghead">When you fight, usually</h3><div class="ch-ticks">${Object.entries(app.over.conditions).map(([k, t]) => `<label><input type="checkbox" id="when-${k}" data-when="${k}"${m.conditions.includes(k) ? " checked" : ""}><span>${esc(t)}</span></label>`).join("")}</div>
      <p class="ch-note">Passives and items that need one of these count for nothing until you tick it.</p>`;
  },

  // --- right: rewards and history ---
  rewards() {
    const all = app.me.rewards, got = app.me.quests, take = (r, v) => `data-act="sheet-reward" data-v="${value({ reward: r.id, value: v })}"`;
    const item = r => `<li><h4>${esc(r.who)}</h4><small>${esc(r.area)}${r.turnIn ? `, handed in at ${esc(r.turnIn)}` : ""}</small>
      ${r.options ? `<div role="group" aria-label="${esc(r.who)}">${r.options.map((o, i) => `<button ${take(r, got[r.id] === i ? false : i)} aria-pressed="${got[r.id] === i}"><i>${i + 1}</i><span>${o.map(esc).join("<br>")}</span></button>`).join("")}</div>`
        : `<button class="ch-got" ${take(r, got[r.id] === undefined)} aria-pressed="${got[r.id] !== undefined}"><i></i><span>${esc(rewardGain(r))}</span></button>`}${r.unconfirmed ? "<small>Not confirmed by a second source</small>" : ""}</li>`;
    if (!all.length) return "<p class=\"ch-lead\">The rewards of this league are not described yet.</p>";
    return `<p class="ch-lead">${app.me.plan ? "Permanent rewards. The numbers of the complete build count those ticked here." : "What you have taken so far. Your numbers count it."}</p>
      ${[...new Set(all.map(r => r.act))].map(a => { const list = all.filter(r => r.act === a), done = list.filter(r => got[r.id] !== undefined).length;
        return fold(`rewards ${a}`, `Act ${a}<small>${done === list.length ? "all taken" : `${done} of ${list.length} taken`}</small>`, `<ul>${list.map(item).join("")}</ul>`); }).join("")}`;
  },
  history: () => `<p class="ch-lead">Every change is kept. Going back is a change too, so you can undo it.</p><ol class="ch-past">${app.me.history.map((h, i) => `<li><div><b>${esc(h.what)}</b><small>Level ${h.level}, ${esc(h.at)}</small></div>${i ? act("restore", "Go back to this", { entry: h.id }, "gbtn") : "<small>Now</small>"}</li>`).join("")}</ol>`,

  beside(side, title, list, html) { return `<h2 class="win-title">${title}</h2>${this.tabs(side, list, this[side])}<div class="win-body" data-keep="sheet ${side} ${this[side]}">${html}</div>`; },
  draw() {
    if (!$("ch-main")) return;
    panels.write($("ch-left"), this.beside("left", app.me.plan ? "Progress" : "Your goal", [["goal", app.me.plan ? "Numbers" : "Goal"], ["settings", "Settings"]], this[this.left]()));
    panels.write($("ch-main"), this.main());
    panels.write($("ch-right"), this.beside("right", this.right === "rewards" ? "Rewards" : "History", [["rewards", "Rewards"], ["history", "History"]], this[this.right]()));
  },
  async load() {
    aims.open();
    if (this.who !== app.me.id) { // the rewards of the act the character is in are open
      this.who = app.me.id;
      for (const key of [...folds]) if (key.startsWith("rewards ")) folds.delete(key);
      folds.add(`rewards ${goal.mine() || app.me.rewards.at(-1)?.act}`);
    }
    this.draw();
    if (!goal.follows()) return;
    const key = aims.key, act = hud.act(), acts = app.me.plan ? [act, hud.acts()[hud.acts().indexOf(act) - 1], 0] : [act];
    try {
      for (const a of new Set(acts)) {
        if (a === undefined || aims.acts.has(a)) continue;
        const found = await request(`goal?id=${app.me.id}&act=${a}`);
        if (key !== aims.key) return;
        aims.acts.set(a, found);
        this.draw();
      }
    } catch (e) { say(e.message, true); }
  },
};

views.character = {
  html: () => `<section class="win ch-side" id="ch-left" aria-label="Goal and settings"></section><section class="win middle ch-main" id="ch-main"></section><section class="win ch-side" id="ch-right" aria-label="Rewards and history"></section>`,
  show: () => sheet.load(),
  start() {
    $("main").addEventListener("change", e => {
      const { set, when } = e.target.dataset;
      if (set) change("update", { [set]: set === "penalty" ? +e.target.value : e.target.value }, "Saved");
      if (when) change("update", { conditions: [...document.querySelectorAll("[data-when]:checked")].map(c => c.dataset.when) }, "Saved");
    });
  },
};
actions["sheet-tab"] = ([side, tab]) => { sheet[side] = tab; sheet.draw(); };
actions["sheet-set"] = v => change("update", v, "Saved");
actions["sheet-reward"] = v => change("quest", v);
actions.restore = v => change("restore", v, "Went back");
