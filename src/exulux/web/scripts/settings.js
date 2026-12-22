// "Settings": what the advice counts for this character, the game, the files, and Exulux itself. What concerns one build is on Builds.
const FOCUS = [["damage", "Damage first"], ["balanced", "Both equally"], ["survival", "Survival first"]];
const radios = (name, list, chosen) => list.map(([v, label]) => `<label><input type="radio" name="${name}" value="${esc(v)}"${v === chosen ? " checked" : ""}>${esc(label)}</label>`).join("");
// A switch: what Exulux may ask on the internet by itself
const asks = (what, title, note) => `<button class="gr-switch" role="switch" aria-checked="${app.over.asks[what]}" data-act="network" data-v="${value({ what, on: !app.over.asks[what] })}"><span><b>${title}</b><small>${note}</small></span><i></i></button>`;

views.settings = {
  html() {
    const m = app.me, on = app.live?.on, l = app.over.league;
    return `<h1 class="away">Settings</h1><section class="win"><h2 class="win-title">${esc(m.name)}</h2><div class="win-body st-body" data-keep="settings"><form data-form="settings" class="bd-form">
        <label>Level <input name="level" type="number" min="1" max="100" value="${m.level}" required></label>
        <label>Ascendancy <select name="ascendancy">${options([["", "None yet"], ...m.ascendancies], m.ascendancy)}</select></label>
        <fieldset><legend>Advice favours</legend>${radios("focus", FOCUS, m.focus)}</fieldset>
        <label>Resistance penalty from the campaign <select name="penalty">${options([0, -10, -20, -30, -40, -50, -60].map(p => [String(p), `${p}%`]), String(m.penalty))}</select></label>
        <p class="bd-note">${m.plan ? "A complete build counts the one of the endgame, -60%." : "It follows your level, 10% more after each act. Change it if the resistances do not match the ones in the game."}</p>
        <label>Numbers are counted against <select name="enemy">${options(Object.entries(app.over.enemies), m.enemy)}</select></label>
        <fieldset><legend>When you fight, usually</legend>${Object.entries(app.over.conditions).map(([id, label]) => `<label><input type="checkbox" name="conditions" value="${id}"${m.conditions.includes(id) ? " checked" : ""}>${esc(label)}</label>`).join("")}</fieldset>
        <p class="bd-note">Passives and items that need one of these count for nothing until you tick it.</p>
        <p><button class="gbtn on">Save settings</button></p></form></div></section>
      <section class="win st-main middle"><h2 class="win-title">The game and your files</h2><div class="win-body st-body" data-keep="files">
        ${m.plan ? "" : `<h3 class="ghead">Follow my game</h3><p>Exulux reads the game's log file on this computer to see your zone, your level and the passives you take. It keeps none of the chat, sends nothing anywhere, and asks before it changes your character.</p>
        <form data-form="log" class="bd-form">${on ? "" : `<label>Path of Client.txt, only if the game is not found on its own <input name="path" spellcheck="false" autocomplete="off" placeholder="C:\\Games\\Path of Exile 2\\logs\\Client.txt"></label>`}
        <p>${on ? act("follow", "Stop following", { on: false }, "gbtn") : `<button class="gbtn">Follow my game</button>`}</p></form>`}
        <h3 class="ghead">Copy of all my builds</h3><p>One file with every character and build, to keep safe or to open on another computer.</p>
        <p><a class="gbtn" href="/app/files/builds.json" download>Save a copy</a></p>
        <form data-form="add-backup" class="bd-form"><label>Add the builds of a copy <input type="file" name="file" accept=".json" required></label><p><button class="gbtn">Add these builds</button></p></form>
        <h3 class="ghead">What leaves this computer</h3><p>No account and no tracking. Nothing about you or your characters is sent.</p>
        ${asks("versions", "Look for new versions", "Asks github.com every few hours.")}${asks("pictures", "Download missing pictures", "Items and gems, from repoe-fork.github.io. Those already here always show.")}</div></section>
      <section class="win"><h2 class="win-title">Exulux</h2><div class="win-body st-body" data-keep="about">
        <h3 class="ghead">Size of the interface</h3>${size.html()}<p class="bd-note">The passive tree keeps its own zoom.</p>
        ${motion.html()}
        <h3 class="ghead">Version ${esc(app.over.version)}</h3><p>${newVersion() || (app.over.asks.versions ? "Exulux looks by itself for a newer version." : "Exulux does not look for a newer version by itself.")}</p><p>${act("update-look", "Look for a new version", undefined, "gbtn")}</p>
        <h3 class="ghead">About</h3><p>${esc(l.name)}, game version ${esc(l.gameVersion)}, Path of Building data of ${esc(l.pobDate)}.</p>${l.late ? `<p class="down">A game patch came out after this data, so some numbers may be out of date.</p>` : ""}
        <p>Not affiliated with or endorsed by Grinding Gear Games. Numbers by the Path of Building Community.</p><p><a href="https://github.com/zoom26042604/exulux" target="_blank" rel="noopener">Source and help</a></p></div></section>`;
  },
};

actions.settings = (_, form) => {
  const d = new FormData(form), ascendancy = d.get("ascendancy");
  return change("update", { ...(ascendancy !== app.me.ascendancy && { ascendancy }), level: +d.get("level"), focus: d.get("focus"), ...(+d.get("penalty") !== app.me.penalty && { penalty: +d.get("penalty") }), enemy: d.get("enemy"), conditions: d.getAll("conditions") }, "Settings saved");
};
actions.network = v => change("network", v, v.on ? "Turned on" : "Turned off");
actions.log = async (_, form) => { await change("log", { on: true, path: new FormData(form).get("path") || null }, "Following your game"); await live.update(); draw(true); };
actions["add-backup"] = async (_, form) => {
  if (await change("add-backup", { text: await new FormData(form).get("file").text() }, "Builds added")) location.hash = "builds";
};
