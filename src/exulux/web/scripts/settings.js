// "Settings": character settings, import and following the game.
const FOCUS = [["damage", "Damage first"], ["balanced", "Both equally"], ["survival", "Survival first"]];
const radios = (name, list, chosen) => list.map(([v, label]) => `<label><input type="radio" name="${name}" value="${esc(v)}"${v === chosen ? " checked" : ""}>${esc(label)}</label>`).join("");

views.settings = {
  html() {
    const m = app.me, on = app.live?.on;
    return `<div class="halves"><div><section><h2>${esc(m.name)}</h2><form data-form="settings" class="fields">
        <label>Name <input name="name" value="${esc(m.name)}" required maxlength="40" autocomplete="off"></label>
        <label>Level <input name="level" type="number" min="1" max="100" value="${m.level}" required></label>
        <label>Ascendancy <select name="ascendancy">${options([["", "None yet"], ...m.ascendancies], m.ascendancy)}</select></label>
        <fieldset><legend>Advice favours</legend>${radios("focus", FOCUS, m.focus)}</fieldset>
        <label>Resistance penalty from the campaign <select name="penalty">${options([0, -10, -20, -30, -40, -50, -60].map(p => [String(p), `${p}%`]), String(m.penalty))}</select></label>
        <p class="hint">Change it until the resistances on the Character page match the ones in game.</p>
        <label>Numbers are counted against <select name="enemy">${options(Object.entries(app.over.enemies), m.enemy)}</select></label>
        <fieldset><legend>When you fight, usually</legend>${Object.entries(app.over.conditions).map(([id, label]) => `<label><input type="checkbox" name="conditions" value="${id}"${m.conditions.includes(id) ? " checked" : ""}>${esc(label)}</label>`).join("")}</fieldset>
        <p class="hint">Passives and items that need one of these count for nothing until you tick it.</p>
        <p><button class="button">Save settings</button></p></form></section></div><div>
      ${m.plan ? "" : `<section><h2>Follow my game</h2><p class="wide">Exulux reads the game's log file on this computer to see your zone, your level and the passives you take. It keeps none of the chat, sends nothing anywhere, and asks before it changes your character.</p>
        <form data-form="log" class="fields">${on ? "" : `<label>Path of Client.txt, only if the game is not found on its own <input name="path" spellcheck="false" autocomplete="off" placeholder="C:\\Games\\Path of Exile 2\\logs\\Client.txt"></label>`}
        <p>${on ? act("follow", "Stop following", { on: false }) : `<button class="button">Follow my game</button>`}</p></form></section>`}
      <section><h2>Size of the interface</h2>${size.html()}<p class="hint">The passive tree keeps its own zoom.</p></section>
      <section><h2>Import</h2><p class="wide">Replace the passives, gems and items of ${esc(m.name)} with a Path of Building code, or with the text of a .build file. You can go back from the history.</p>
        <form data-form="import" class="fields"><label>Code or file text <textarea name="text" rows="4" spellcheck="false" required></textarea></label><p><button class="button">Import</button></p></form></section>
      <section><h2>Copy of all my builds</h2><p class="wide">One file with every character and build, to keep safe or to open on another computer.</p>
        <p><a class="button" href="/app/files/builds.json" download>Save a copy</a></p>
        <form data-form="add-backup" class="fields"><label>Add the builds of a copy <input type="file" name="file" accept=".json" required></label><p><button class="button">Add these builds</button></p></form></section>
      <section><h2>Delete ${esc(m.name)}</h2><form data-form="delete" class="fields"><label>Type the name to confirm. This also deletes the history, and cannot be undone. <input name="confirm" autocomplete="off" required></label><p><button class="button">Delete</button></p></form></section>
      <section><h2>About</h2><p>Exulux ${esc(app.over.version)}. ${newVersion() || "It asks GitHub by itself if there is a newer version."}</p>
        <p>${act("update-look", "Look for a new version")}</p>
        <p class="hint">Not affiliated with or endorsed by Grinding Gear Games. Numbers by the Path of Building Community. <a href="https://github.com/zoom26042604/exulux" target="_blank" rel="noopener">Source and help</a></p></section></div></div>`;
  },
};

actions.settings = (_, form) => {
  const d = new FormData(form), ascendancy = d.get("ascendancy");
  return change("update", { ...(ascendancy !== app.me.ascendancy && { ascendancy }), name: d.get("name"), level: +d.get("level"), focus: d.get("focus"), penalty: +d.get("penalty"), enemy: d.get("enemy"), conditions: d.getAll("conditions") }, "Settings saved");
};
actions.log = async (_, form) => { await change("log", { on: true, path: new FormData(form).get("path") || null }, "Following your game"); await live.update(); draw(true); };
actions.import = async (_, form) => { if (await change("import", { text: new FormData(form).get("text") }, "Imported")) location.hash = "character"; };
actions["add-backup"] = async (_, form) => {
  if (await change("add-backup", { text: await new FormData(form).get("file").text() }, "Builds added")) location.hash = "characters";
};
actions.delete = async (_, form) => {
  if (new FormData(form).get("confirm").trim() !== app.me.name) return say("The name does not match.", true);
  await send("delete"); app.me = null; app.live = null; location.hash = "characters"; await refresh();
};
