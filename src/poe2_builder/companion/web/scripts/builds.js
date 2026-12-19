// « Builds » : tous les personnages, les builds préparés et les guides, et de quoi en créer.
// Un dossier qui ne contient que des personnages enregistrés n'est pas un guide à suivre
const followable = () => app.over.guides.filter(g => g.stages.some(s => !app.over.saved[`${g.folder}/${s.file}`]));
const plans = () => app.over.characters.filter(c => c.plan), heroes = () => app.over.characters.filter(c => !c.plan);
const aims = () => [...followable().map(g => [JSON.stringify({ folder: g.folder }), g.title]),
  ...plans().filter(p => p.id !== app.me?.id).map(p => [JSON.stringify({ plan: p.id }), `${p.name}, your build`]), ["null", "Nothing for now"]];

const tile = c => {
  const open = c.id === app.me?.id;
  return `<li class="tile${open ? " open" : ""}"><button data-act="open" data-v="${value({ id: c.id })}" ${open ? 'aria-current="true"' : ""}>
    ${c.art ? `<img src="${ASSETS}/art/${esc(c.art)}" alt="" width="1100" height="1100" loading="lazy">` : ""}
    <span><b>${esc(c.name)}</b><span class="who">${esc([c.ascendancy, c.class].filter(Boolean).join(" "))}, level ${c.level}</span>
    <small>${c.aim ? `Aiming for ${esc(c.aim)}` : c.plan ? `Last changed ${esc(c.last)}` : "Not aiming for a build yet"}</small></span></button>
    ${c.plan && app.me && !app.me.plan ? (app.me.follow?.plan === c.id ? `<p class="up">${esc(app.me.name)} aims for this</p>` : act("guide", `Aim for this with ${esc(app.me.name)}`, { plan: c.id }, "link")) : ""}</li>`;
};

const guideRow = g => {
  const f = app.me?.follow, t = app.me?.target, on = f?.folder === g.folder;
  return `<li><h3 class="${on ? "followed" : ""}">${esc(g.title)}</h3><p>${esc(g.summary)}</p>
    ${on ? `<p><label>Stage to aim for <select data-stage-pick="${esc(g.folder)}">${options([["", `Automatic${f.stage ? "" : `, now ${t.label}`}`], ...g.stages.map(s => [s.file, s.label])], f.stage ?? "")}</select></label></p>` : ""}
    <p class="row">${!app.me ? "" : on ? act("guide", "Stop following", null, "link") : act("guide", `Follow with ${esc(app.me.name)}`, { folder: g.folder })}
      ${act("new-from", "Make my own version", { folder: g.folder, file: g.stages.at(-1).file, title: g.title }, "link")}
      ${g.page ? `<a class="link" href="${esc(g.page)}">Read the guide</a>` : ""}
      ${on ? `<a class="link" href="/app/files/target.build?guide=${encodeURIComponent(g.folder)}&amp;stage=${encodeURIComponent(t.file)}" download>Download ${esc(t.label)} for the game</a>` : ""}</p></li>`;
};

const creation = () => {
  const group = (label, list) => list.length ? `<optgroup label="${esc(label)}">${options(list)}</optgroup>` : "", v = x => JSON.stringify(x);
  return `<form data-form="create" class="fields" id="create">
    <fieldset><legend>What is it?</legend><label><input type="radio" name="plan" value="" checked>A character I play</label>
      <label><input type="radio" name="plan" value="1">A build I am planning</label></fieldset>
    <label>Name <input name="name" required maxlength="40" autocomplete="off"></label>
    <p class="hint">For a character, use the same name as in game, so the companion recognises your level in the game log.</p>
    <label>Start from <select name="start">${group("A class, at level 1", app.over.classes.map(c => [v({ class: c }), c]))}
      ${group("One of my builds", app.over.characters.map(c => [v({ copy: c.id }), `${c.name}, level ${c.level}`]))}
      ${app.over.guides.map(g => group(g.title, g.stages.map(s => app.over.saved[`${g.folder}/${s.file}`] ? [v({ from: `${g.folder}/${s.file}` }), `${s.label}, as saved`]
        : [v({ stage: { folder: g.folder, file: s.file } }), s.label]))).join("")}</select></label>
    <label>Build to aim for <select name="guide">${options(aims(), "null")}</select></label>
    <p><button class="button">Create</button></p></form>`;
};

views.builds = {
  html: () => `<section><h2>My characters</h2>${heroes().length ? `<ul class="tiles">${heroes().map(tile).join("")}</ul>` : "<p>No character yet. Create one below.</p>"}</section>
    <section><h2>Builds I am planning</h2>${plans().length ? `<ul class="tiles">${plans().map(tile).join("")}</ul>`
      : "<p class=\"wide\">Prepare a build here, then aim for it with a character. The Now page will compare the two, like it does with a guide.</p>"}</section>
    <section><h2>Guides</h2><p class="wide">With a guide, the companion aims for the first stage above your level.</p><ul class="guides">${followable().map(guideRow).join("")}</ul></section>
    <section id="new"><h2>New character or build</h2>${creation()}</section>`,
};
views.welcome = { html: () => `<section><h1>Who are you playing?</h1><p class="wide">The companion keeps your characters on this computer, and tells you what to take next from the start of the campaign to the endgame.</p>${creation()}</section>` };

actions.guide = guide => change("update", { guide }, guide ? "Target changed" : "Not aiming for a build any more");
actions.open = async v => { await switchTo(v.id); location.hash = "now"; };
actions["new-from"] = v => {
  const form = $("create");
  form.elements.plan.value = "1";
  form.elements.start.value = JSON.stringify({ stage: { folder: v.folder, file: v.file } });
  form.elements.name.value = `My ${v.title}`.slice(0, 40);
  $("new").scrollIntoView({ block: "start" }); form.elements.name.focus({ preventScroll: true }); form.elements.name.select();
};
actions.create = async (_, form) => {
  const d = new FormData(form);
  document.body.setAttribute("aria-busy", "true");
  try {
    await send("create", { name: d.get("name"), plan: !!d.get("plan"), guide: JSON.parse(d.get("guide")), ...JSON.parse(d.get("start")) });
    app.me = null; app.live = null;
    location.hash = d.get("plan") ? "character" : "now";
    await refresh(); live.update();
  } catch (e) { say(e.message, true); } finally { document.body.removeAttribute("aria-busy"); }
};
document.addEventListener("change", e => {
  const folder = e.target.dataset.stagePick;
  if (folder) change("update", { guide: { folder, stage: e.target.value || null } }, "Target changed");
});
