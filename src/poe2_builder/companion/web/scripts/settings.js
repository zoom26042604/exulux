// « Settings » : réglages du personnage, import, suivi du jeu, et création d'un personnage.
const FOCUS = [["damage", "Damage first"], ["balanced", "Both equally"], ["survival", "Survival first"]];
const radios = (name, list, chosen) => list.map(([v, label]) => `<label><input type="radio" name="${name}" value="${esc(v)}"${v === chosen ? " checked" : ""}>${esc(label)}</label>`).join("");

const creation = () => `<form data-form="create" class="fields">
  <label>Character name <input name="name" required maxlength="40" autocomplete="off"></label>
  <p class="hint">Use the same name as in game, so the companion recognises your level in the game log.</p>
  <label>Start from <select name="start">${options([...Object.entries(app.over.saved).map(([id, label]) => [`from:${id}`, `${label}, as saved in this project`]), ...app.over.classes.map(c => [`class:${c}`, `${c}, level 1`])])}</select></label>
  <label>Guide to follow <select name="guide">${options([...followable().map(g => [g.folder, g.title]), ["", "None for now"]])}</select></label>
  <p><button class="button">Create character</button></p></form>`;

views.settings = {
  html() {
    const m = app.me, on = app.live?.on;
    return `<section><h2>${esc(m.name)}</h2><form data-form="settings" class="fields">
        <label>Name <input name="name" value="${esc(m.name)}" required maxlength="40" autocomplete="off"></label>
        <label>Level <input name="level" type="number" min="1" max="100" value="${m.level}" required></label>
        <fieldset><legend>Advice favours</legend>${radios("focus", FOCUS, m.focus)}</fieldset>
        <label>Resistance penalty from the campaign <select name="penalty">${options([0, -10, -20, -30, -40, -50, -60].map(p => [String(p), `${p}%`]), String(m.penalty))}</select></label>
        <p class="hint">Change it until the resistances on the Character page match the ones in game.</p>
        <fieldset><legend>When you fight, usually</legend>${Object.entries(app.over.conditions).map(([id, label]) => `<label><input type="checkbox" name="conditions" value="${id}"${m.conditions.includes(id) ? " checked" : ""}>${esc(label)}</label>`).join("")}</fieldset>
        <p class="hint">Passives and items that need one of these count for nothing until you tick it.</p>
        <p><button class="button">Save settings</button></p></form></section>
      <section><h2>Follow my game</h2><p class="wide">The companion reads the game's log file on this computer to see your zone, your level and the passives you take. It keeps none of the chat, sends nothing anywhere, and asks before it changes your character.</p>
        <form data-form="log" class="fields">${on ? "" : `<label>Path of Client.txt, only if the game is not found on its own <input name="path" spellcheck="false" autocomplete="off" placeholder="C:\\Games\\Path of Exile 2\\logs\\Client.txt"></label>`}
        <p>${on ? act("follow", "Stop following", { on: false }) : `<button class="button">Follow my game</button>`}</p></form></section>
      <section><h2>Import</h2><p class="wide">Replace this character's passives, gems and items with a Path of Building code, or with the text of a .build file. You can go back from the history.</p>
        <form data-form="import" class="fields"><label>Code or file text <textarea name="text" rows="4" spellcheck="false" required></textarea></label><p><button class="button">Import</button></p></form></section>
      <section><h2>Another character</h2>${creation()}</section>
      <section><h2>Delete ${esc(m.name)}</h2><form data-form="delete" class="fields"><label>Type the name to confirm. This also deletes the history, and cannot be undone. <input name="confirm" autocomplete="off" required></label><p><button class="button">Delete character</button></p></form></section>`;
  },
};
views.welcome = { html: () => `<section><h1>Who are you playing?</h1><p class="wide">The companion keeps your character here, on this computer, and tells you what to take next from the start of the campaign to the endgame.</p>${creation()}</section>` };

actions.create = async (_, form) => {
  const d = new FormData(form), [kind, start] = [d.get("start").slice(0, d.get("start").indexOf(":")), d.get("start").slice(d.get("start").indexOf(":") + 1)];
  try {
    await send("create", { name: d.get("name"), [kind]: start, guide: d.get("guide") || null });
    app.me = null; app.live = null;
    location.hash = "now";
    await refresh(); live.update();
  } catch (e) { say(e.message, true); }
};
actions.settings = (_, form) => {
  const d = new FormData(form);
  return change("update", { name: d.get("name"), level: +d.get("level"), focus: d.get("focus"), penalty: +d.get("penalty"), conditions: d.getAll("conditions") }, "Settings saved");
};
actions.log = async (_, form) => { await change("log", { on: true, path: new FormData(form).get("path") || null }, "Following your game"); await live.update(); draw(true); };
actions.import = async (_, form) => { if (await change("import", { text: new FormData(form).get("text") }, "Imported")) location.hash = "character"; };
actions.delete = async (_, form) => {
  if (new FormData(form).get("confirm").trim() !== app.me.name) return say("The name does not match.", true);
  await send("delete"); app.me = null; app.live = null; location.hash = "now"; await refresh();
};
