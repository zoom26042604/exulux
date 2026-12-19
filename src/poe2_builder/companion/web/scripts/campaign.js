// « Campaign » : récompenses permanentes, à cocher une fois obtenues.
const reward = r => {
  const got = app.me.quests[r.id], where = `${r.area}${r.turnIn ? `, handed in at ${r.turnIn}` : ""}`;
  const note = r.unconfirmed ? "<small>Not confirmed by a second source</small>" : "";
  if (!r.options) return `<li class="${got ? "done" : ""}"><label><input type="checkbox" data-reward-check="${r.id}"${got ? " checked" : ""}>
    <span><b>${esc(r.who)}</b><small>${esc(where)}</small><span class="reward">${esc(rewardGain(r))}</span>${note}</span></label></li>`;
  return `<li class="${got !== undefined ? "done" : ""}"><fieldset><legend><b>${esc(r.who)}</b><small>${esc(where)}</small></legend>
    ${[["", "Not yet"], ...r.options.map((o, i) => [i, o.join(", ")])].map(([v, label]) => `<label><input type="radio" name="${r.id}" data-reward-pick="${r.id}" value="${v}"${
      (got ?? "") === v ? " checked" : ""}><span class="${v === "" ? "" : "reward"}">${esc(label)}</span></label>`).join("")}${note}</fieldset></li>`;
};

views.campaign = {
  html() {
    const all = app.me.rewards, left = all.filter(r => app.me.quests[r.id] === undefined), points = left.reduce((n, r) => n + (r.points ?? 0), 0);
    if (!all.length) return "<section><h2>Campaign rewards</h2><p>The rewards of this league are not listed yet.</p></section>";
    return `<section><h2>Campaign rewards</h2><p>${left.length ? `${plural(left.length, "permanent reward")} left${points ? `, with ${plural(points, "passive point")}` : ""}.` : "You have every permanent reward."} Tick what you have: your numbers follow.</p>
      <div class="acts">${[...new Set(all.map(r => r.act))].map(a => `<div><h3>Act ${a}</h3><ul>${all.filter(r => r.act === a).map(reward).join("")}</ul></div>`).join("")}</div></section>`;
  },
};
document.addEventListener("change", e => {
  const { rewardCheck, rewardPick } = e.target.dataset;
  if (rewardCheck) change("quest", { reward: rewardCheck, value: e.target.checked });
  if (rewardPick) change("quest", { reward: rewardPick, value: e.target.value === "" ? false : +e.target.value });
});
