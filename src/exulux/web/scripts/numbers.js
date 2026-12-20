// Numbers of the build, calculated by Path of Building.
const numbers = {
  head: () => `<div class="stage-head"><div><h2 id="stage-name"></h2></div>
    <div class="stage-file"><a class="button" id="build-file" download>Download for the game</a>
    <p class="hint">Goes in Documents\\My Games\\Path of Exile 2\\BuildPlanner</p></div></div>`,

  show(title, file) {
    const s = stage(), value = k => s.stats[k], gap = s.items.find(i => i.missing)?.name;
    const row = (k, label, unit = "", note = "", kind = "") => value(k) ? `<div class="${kind}"><dt>${label}</dt><dd>${fmt(value(k))}${unit}${note}</dd></div>` : "";
    const resist = (k, label) => `<div class="${label.toLowerCase()}"><dt>${label}</dt><dd>${fmt(value(k) ?? 0)}%<small>of ${fmt(value(k + "Max") || 75)}%</small></dd></div>`;
    $("stage-name").textContent = title;
    $("build-file").href = file;
    $("figures").innerHTML = `
      <dl>${row("CombinedDPS", "DPS", "", gap ? `<small class="down">without ${esc(gap.split(", ")[0])}</small>` : "", "main")}
        ${row("TotalEHP", "Effective hit pool", "", "", "main")}</dl>
      <dl>${row("EnergyShield", "Energy Shield")}${row("Life", "Life")}${row("Mana", "Mana")}${row("Spirit", "Spirit")}
        ${row("Armour", "Armour")}${row("Evasion", "Evasion")}${row("CritChance", "Critical hit chance", "%")}</dl>
      <dl class="resists">${resist("FireResist", "Fire")}${resist("ColdResist", "Cold")}${resist("LightningResist", "Lightning")}${resist("ChaosResist", "Chaos")}</dl>
      ${counted()}
      ${s.notes.length ? `<details class="limits"><summary>What these numbers leave out (${s.notes.length})</summary><ul>${s.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></details>` : ""}`;
  },
};
