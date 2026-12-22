// The build to follow, as it should be at the end of each act. One act is chosen for the whole application:
// every page shows the same one.
const goal = {
  // act: number, 0 for the complete build, null until we know. picked: the player chose it, so every page follows
  act: null, picked: false, who: null, data: new Map(),

  follows: () => app.me.plan || app.me.target,
  // The act of the character's level. Past the campaign: the complete build
  mine: () => app.over.acts.find(a => app.me.level <= a.levels[1])?.act ?? 0,

  reset() {
    const key = `${app.me.id} ${app.me.target?.key ?? ""}`;
    if (this.who !== key) { this.who = key; this.act = null; this.picked = false; this.data.clear(); }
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

  level: () => app.me.plan ? app.me.level : app.me.target?.level,

  // An item to look for shows the range of its tier, not the roll of an example
  range: m => m.affixes?.length === 1 ? ranged(m.affixes[0].range) : m.line,

  showGems: () => aims.show(), // the Skills page, in gems.js
};
actions["goal-act"] = async act => {
  goal.act = act; goal.picked = true;
  if (app.view === "now") await now.showAct();
  if (app.view === "passives") await plan.showAct();
  if (app.view === "gems") await goal.showGems();
  if (app.view === "gear") await bag.load();
  if (app.view === "merchants") await merchants.draw();
};
// Opens the passive tree on a jewel socket
actions["goal-socket"] = id => { plan.asked = id; location.hash = "#passives"; };
