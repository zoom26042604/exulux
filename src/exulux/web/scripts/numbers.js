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
    $("all-stats").innerHTML = numbers.sheet(s.stats);
  },

  // Everything else of the game's character panel, in its groups. A line PoB gives no value for is left out.
  sheet(v) {
    const n = (x, d = 0) => x.toLocaleString("en-US", { maximumFractionDigits: d }).replace("-", "−");
    const pct = x => `${n(x, 1)}%`, more = x => `${x >= 1 ? "+" : ""}${n((x - 1) * 100, 1)}%`;
    const of = (k, max) => v[max] ? `${fmt(v[k] ?? 0)}<small>of ${fmt(v[max])}</small>` : fmt(v[k] ?? 0);
    const need = k => v["Req" + k] > (v[k] ?? 0) ? `<small class="down">needs ${fmt(v["Req" + k])}</small>` : v["Req" + k] ? `<small>needs ${fmt(v["Req" + k])}</small>` : "";
    const groups = [
      ["Attributes", [["Strength", "Str", x => fmt(x) + need("Str"), true], ["Dexterity", "Dex", x => fmt(x) + need("Dex"), true],
        ["Intelligence", "Int", x => fmt(x) + need("Int"), true]]],
      ["Life and mana", [["Life left after reservation", "LifeUnreserved", fmt], ["Life regeneration per second", "LifeRegenRecovery", x => n(x, 1)],
        ["Mana left after reservation", "ManaUnreserved", fmt], ["Mana regeneration per second", "ManaRegenRecovery", x => n(x, 1)],
        ["Energy Shield recharge per second", "EnergyShieldRecharge", fmt], ["Energy Shield recharge delay", "EnergyShieldRechargeDelay", x => `${n(x, 2)} s`],
        ["Spirit left", "SpiritUnreserved", fmt], ["Ward", "Ward", fmt], ["Rage", "Rage", () => of("Rage", "MaximumRage")]]],
      ["Defences", [["Physical damage reduction", "PhysicalDamageReduction", pct], ["Chance to evade", "EvadeChance", pct],
        ["Chance to deflect", "DeflectChance", pct], ...(v.DeflectChance ? [["Damage deflected", "DeflectEffect", pct]] : []), ["Block chance", "BlockChance", pct],
        ["Spell block chance", "SpellBlockChance", pct], ["Stun threshold", "StunThreshold", fmt], ["Ailment threshold", "AilmentThreshold", fmt],
        ["Chance to avoid stun", "StunAvoidChance", pct], ["Time to die against the boss", "EHPSurvivalTime", x => `${n(x, 1)} s`]]],
      ["Main skill", [["Average damage per use", "AverageDamage", fmt], ["Uses per second", "Speed", x => n(x, 2)],
        ["Chance to hit", "HitChance", pct], ["Critical hit chance", "CritChance", pct], ["Critical damage multiplier", "CritMultiplier", x => `×${n(x, 2)}`],
        ["Area radius", "AreaOfEffectRadiusMetres", x => `${n(x, 1)} m`], ["Mana per use", "ManaCost", fmt],
        ["Mana per second", "ManaPerSecondCost", x => n(x, 1)], ["Poison damage per second", "PoisonDPS", fmt]]],
      ["Charges", [["Maximum Endurance Charges", "EnduranceChargesMax", fmt], ["Maximum Frenzy Charges", "FrenzyChargesMax", fmt],
        ["Maximum Power Charges", "PowerChargesMax", fmt]]],
      ["Ailments on you", [["Freeze duration", "SelfFreezeDuration", pct], ["Shock duration", "SelfShockDuration", pct],
        ["Ignite duration", "SelfIgniteDuration", pct], ["Chill effect", "SelfChillEffect", pct], ["Poison duration", "SelfPoisonDuration", pct],
        ["Bleeding duration", "SelfBleedDuration", pct]]],
      ["Other", [["Movement speed", "EffectiveMovementSpeedMod", more, true], ["Presence radius", "PresenceRadiusMetres", x => `${n(x, 1)} m`],
        ["Charm slots", "CharmLimit", fmt], ["Item rarity", "EffectiveLootRarityMod", more, true]]],
    ];
    return `<div class="all-stats">${groups.map(([title, rows]) => {
      const shown = rows.filter(([, k, , always]) => always ? v[k] != null : v[k]);
      return shown.length ? `<section><h3>${title}</h3><dl>${shown.map(([label, k, show]) => `<div><dt>${label}</dt><dd>${show(v[k])}</dd></div>`).join("")}</dl></section>` : "";
    }).join("")}</div>`;
  },
};
