// Chiffres de l'étape, calculés par Path of Building.
const numbers = {
  head: () => `<div class="stage-head"><div><h2 id="stage-name"></h2><p id="stage-text"></p></div>
    <div class="stage-file"><a class="button" id="build-file" download>Download for the game</a>
    <p class="hint">Goes in Documents\\My Games\\Path of Exile 2\\BuildPlanner</p></div></div>`,

  show() {
    const s = stage(), p = previous(), missing = x => x?.items.find(i => i.missing)?.name;
    const value = k => s.stats[k];
    const change = (k, unit = "") => {
      if (!p || p.stats[k] === undefined || k === "CombinedDPS" && (missing(s) || missing(p))) return "";
      const d = Math.round(value(k)) - Math.round(p.stats[k]);
      return d ? `<small class="${d > 0 ? "up" : "down"}">${d > 0 ? "+" : "−"}${fmt(Math.abs(d))}${unit} since ${esc(p.label)}</small>` : "";
    };
    const row = (k, label, unit = "", note = "", kind = "") => value(k) ? `<div class="${kind}"><dt>${label}</dt><dd>${fmt(value(k))}${unit}${note || change(k, unit)}</dd></div>` : "";
    const resist = (k, label) => `<div class="${label.toLowerCase()}"><dt>${label}</dt><dd>${fmt(value(k) ?? 0)}%<small>of ${fmt(value(k + "Max") || 75)}%</small></dd></div>`;
    const gap = missing(s);
    $("stage-name").textContent = `${s.label}, level ${s.level}`;
    $("stage-text").textContent = s.text;
    $("build-file").href = s.url ?? `files/${encodeURIComponent(s.file)}`;
    $("figures").innerHTML = `
      <dl>${row("CombinedDPS", "DPS", "", gap ? `<small class="down">without ${esc(gap.split(", ")[0])}</small>` : "", "main")}
        ${row("TotalEHP", "Effective hit pool", "", "", "main")}</dl>
      <dl>${row("EnergyShield", "Energy Shield")}${row("Life", "Life")}${row("Mana", "Mana")}${row("Spirit", "Spirit")}
        ${row("Armour", "Armour")}${row("Evasion", "Evasion")}${row("CritChance", "Critical hit chance", "%")}</dl>
      <dl class="resists">${resist("FireResist", "Fire")}${resist("ColdResist", "Cold")}${resist("LightningResist", "Lightning")}${resist("ChaosResist", "Chaos")}</dl>
      ${s.notes.length ? `<details class="limits"><summary>What these numbers leave out (${s.notes.length})</summary><ul>${s.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></details>` : ""}`;
  },
};
