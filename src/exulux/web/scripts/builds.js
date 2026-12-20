// "Builds": the builds planned for the open class, and how to create some. Also holds the shared creation form.
const plans = () => app.over.characters.filter(c => c.plan), heroes = () => app.over.characters.filter(c => !c.plan);
const who = c => [c.ascendancy, c.class].filter(Boolean).join(" ");

const tile = c => {
  const open = c.id === app.me?.id, hero = app.me && !app.me.plan;
  return `<li class="tile${open ? " open" : ""}"><button data-act="open" data-v="${value({ id: c.id })}" ${open ? 'aria-current="true"' : ""}>
    ${c.art ? `<img src="${ASSETS}/art/${esc(c.art)}" alt="" width="1100" height="1100" loading="lazy">` : ""}
    <span><b>${esc(c.name)}</b><span class="who">${esc(who(c))}, level ${c.level}</span>
    <small>${c.aim ? `Aiming for ${esc(c.aim)}` : c.plan ? `Last changed ${esc(c.last)}` : "Not aiming for a build yet"}</small></span></button>
    ${c.plan ? act("road", "Act by act", c.id, "link") : ""}
    ${c.plan && hero ? app.me.target?.plan === c.id ? `<p class="row"><span class="up">${esc(app.me.name)} aims for this</span>${act("aim", "Stop", null, "link")}</p>`
      : act("aim", `Aim for this with ${esc(app.me.name)}`, { plan: c.id }, "link") : ""}</li>`;
};

const creation = plan => {
  const same = app.over.characters.filter(c => c.class === app.me?.class);
  const starts = [["{}", "Nothing, at level 1"], ["import", "A Path of Building code or a .build file"],
    ...plan ? same.map(c => [JSON.stringify({ copy: c.id }), `A copy of ${c.name}, level ${c.level}`]) : []];
  return `<form data-form="create" class="fields" id="create" data-plan="${plan ? 1 : ""}">
    <label>Name <input name="name" required maxlength="40" autocomplete="off"></label>
    ${plan ? "" : `<p class="hint">Use the same name as in game, so Exulux recognises your level in the game log.</p>
      <label>Class <select name="class">${options(app.over.classes.map(c => [c, c]))}</select></label>`}
    <label>Start from <select name="start" data-start>${options(starts, "{}")}</select></label>
    <div id="import-from" class="fields" hidden><label>Path of Building code <textarea name="text" rows="3" spellcheck="false"></textarea></label>
      <label>Or a .build file <input type="file" name="file" accept=".build,.json,.txt"></label>
      <p class="hint">${plan ? "If it is for another class, you will find it with the characters of that class." : "The class comes from the import. The choice above is used only when the import does not say."}</p>
      <p><a class="link" href="#guide">Where to find a build</a></p></div>
    <p><button class="button">Create</button></p></form>`;
};

views.builds = {
  html() {
    const name = app.me.class, mine = plans().filter(c => c.class === name);
    return `<section><h2>My ${esc(name)} builds</h2>${mine.length ? `<ul class="tiles">${mine.map(tile).join("")}</ul>`
      : "<p class=\"wide\">A build is a goal: the tree, gems and items you want in the end. Prepare one here, then aim for it. The Now page will tell you what to take next to get there.</p>"}</section>
    <section id="new"><h2>New ${esc(name)} build</h2>${creation(true)}</section>`;
  },
};

actions.road = async id => { if (app.me?.target?.plan !== id) await switchTo(id); location.hash = "campaign"; };
actions.aim = guide => change("update", { guide }, guide ? "Target changed" : "Not aiming for a build any more");
actions.open = async v => { await switchTo(v.id); location.hash = "now"; };
actions.create = async (_, form) => {
  const d = new FormData(form), plan = !!form.dataset.plan, start = d.get("start");
  document.body.setAttribute("aria-busy", "true");
  try {
    const body = { name: d.get("name"), plan, class: d.get("class") ?? app.me.class };
    if (start === "import") {
      body.text = d.get("text").trim() || (await d.get("file").text()).trim();
      if (!body.text) throw new Error("Paste a code, or choose a file.");
    } else Object.assign(body, JSON.parse(start));
    await send("create", body);
    app.me = null; app.live = null;
    location.hash = plan ? "character" : "now";
    await refresh(); live.update();
  } catch (e) { say(e.message, true); } finally { document.body.removeAttribute("aria-busy"); }
};
document.addEventListener("change", e => { if (e.target.matches("[data-start]")) $("import-from").hidden = e.target.value !== "import"; });
