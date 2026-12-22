// "Builds": your characters, the builds to follow, and how to create some.
const plans = () => app.over.characters.filter(c => c.plan), heroes = () => app.over.characters.filter(c => !c.plan);
const who = c => [c.ascendancy, c.class].filter(Boolean).join(", ");
const classArt = name => app.over.pictures[name] ? `${ASSETS}/art/${esc(app.over.pictures[name])}` : "";

const builds = {
  look: null, making: null, // look: the one shown on the right. making: "hero" or "plan" while one is being created
  chosen() { return app.over.characters.find(c => c.id === this.look) ?? app.over.characters.find(c => c.id === app.me.id); },

  list(all) {
    const open = this.chosen().id;
    return `<ul>${all.map(c => `<li><button class="ps-row" data-act="look" data-v="${c.id}" aria-pressed="${!this.making && c.id === open}">${c.art ? `<img src="${ASSETS}/art/${esc(c.art)}" alt="" loading="lazy">` : "<i></i>"}
      <span><b>${esc(c.name)}</b><small>${esc(who(c))}, level ${c.level}${c.id === app.me.id ? ", open now" : ""}${c.plan ? "" : `<br>${c.aim ? `follows ${esc(c.aim)}` : "no build to follow"}`}</small></span></button></li>`).join("")}</ul>`;
  },
  side() {
    const mine = plans().filter(c => c.class === app.me.class), others = plans().filter(c => c.class !== app.me.class);
    return `<p class="bd-acts">${act("make", "New character", "hero", "gbtn")}${act("make", "New build", "plan", "gbtn")}</p>
      <h3 class="ghead">Your characters</h3>${heroes().length ? this.list(heroes()) : "<p>None yet.</p>"}
      <h3 class="ghead">${esc(app.me.class)} builds</h3>${mine.length ? this.list(mine) : "<p>A build is a goal: the tree, gems and items you want in the end. Follow one, and Now tells you what to take next.</p>"}
      ${others.length ? `<h3 class="ghead">Builds of other classes</h3>${this.list(others)}` : ""}`;
  },

  // Builds a character of this class can follow
  follow(cls, now) {
    const list = plans().filter(c => c.class === cls);
    return `<label>Build to follow <select name="follows">${options([["", "None for now"], ...list.map(c => [String(c.id), c.name])], String(now ?? ""))}</select></label>${list.length ? "" : `<p class="bd-note">No build for this class yet. A character works without one.</p>`}`;
  },
  code: need => `<label>Path of Building code, or the text of a .build file <textarea name="text" rows="3" spellcheck="false"${need ? " required" : ""}></textarea></label>`,
  form(plan, cls) {
    return `<form data-form="create" class="bd-form" id="create" data-plan="${plan ? 1 : ""}">
      <label>${plan ? "Name of the build" : "Name in the game"} <input name="name" required maxlength="40" autocomplete="off"></label>
      ${plan ? "" : `<p class="bd-note">With the same name, Exulux recognises your level in the game log.</p>`}
      <fieldset class="bd-class"><legend>Class</legend>${app.over.classes.map(c => `<label><input type="radio" name="class" value="${esc(c)}"${c === cls ? " checked" : ""}><img src="${classArt(c)}" alt=""><span>${esc(c)}</span></label>`).join("")}</fieldset>
      ${plan ? "" : `<div id="bd-follow">${this.follow(cls)}</div>`}
      ${fold("bd-import", "Start from a build code or file", `${this.code()}<label>Or a .build file <input type="file" name="file" accept=".build,.json,.xml,.txt"></label>
        <p class="bd-note">Class, passives, gems and gear come with it. <a href="#guide">Where to find a build</a></p>`)}
      <p class="bd-acts"><button class="gbtn on">${plan ? "Create the build" : "Create and open"}</button>${app.me ? act("make", "Cancel", null, "gbtn") : `<a class="gbtn" href="#guide">Read how it works</a>`}</p></form>`;
  },

  sheet() {
    const c = this.chosen(), me = app.me, open = c.id === me.id, hero = !me.plan && c.plan && c.class === me.class, followed = me.target?.plan === c.id;
    const history = open && me.history.length > 1 ? fold("bd-history", "History", `<p>Going back is a change too, so you can undo it.</p><ul class="bd-past">${me.history.map((h, i) => `<li><span>${esc(h.what)}<small>${esc(h.at)}, level ${h.level}</small></span>${i ? act("restore", "Go back", h.id, "gbtn") : "<small>now</small>"}</li>`).join("")}</ul>`) : "";
    return `<p>${esc(who(c))}<br>Level ${c.level}, last changed ${esc(c.last)}</p>
      ${open && !me.plan ? `<form class="bd-form" id="bd-aim">${this.follow(c.class, me.target?.plan)}</form>` : c.plan ? "" : `<p>${c.aim ? `Follows ${esc(c.aim)}.` : "Follows no build yet."}</p>`}
      <p class="bd-acts">${open ? `<a class="gbtn on" href="#now">Go to ${c.plan ? "this build" : "this character"}</a>` : act("open", `Open ${c.plan ? "this build" : "this character"}`, { id: c.id }, "gbtn on")}
        ${hero ? act("aim", followed ? `Stop following it with ${esc(me.name)}` : `Follow it with ${esc(me.name)}`, followed ? null : { plan: c.id }, "gbtn") : ""}
        ${act("copy-build", c.plan ? "Make a copy" : "Copy as a build", { id: c.id, name: c.name }, "gbtn")}
        <a class="gbtn" href="/app/files/character.build?id=${c.id}" download>Download for the game</a></p>
      ${open ? `${history}${fold("bd-name", "Rename", `<form data-form="rename" class="bd-form"><label>Name <input name="name" maxlength="40" required autocomplete="off" value="${esc(c.name)}"></label><p><button class="gbtn">Rename</button></p></form>`)}
        ${fold("bd-replace", "Replace with an import", `<form data-form="import" class="bd-form"><p>Its passives, gems and items are replaced. The history keeps the old version.</p>${this.code(true)}<p><button class="gbtn">Replace</button></p></form>`)}
        ${fold("bd-delete", "Delete", `<form data-form="delete" class="bd-form"><label>To confirm, write its name: ${esc(c.name)} <input name="confirm" autocomplete="off" required></label><p class="bd-note">The history goes too. This cannot be undone.</p><p><button class="gbtn">Delete for good</button></p></form>`)}`
        : `<p class="bd-note">Open it to rename it, replace it, delete it or go back in its history.</p>`}`;
  },

  draw() {
    if (!$("bd-list")) return;
    const c = this.chosen(), plan = this.making === "plan";
    panels.write($("bd-list"), this.side());
    $("bd-title").textContent = this.making ? plan ? "New build" : "New character" : c.name;
    panels.write($("bd-sheet"), this.making ? this.form(plan, app.me.class) : this.sheet());
    $("bd-art").src = this.making ? classArt(app.me.class) : c.art ? `${ASSETS}/art/${esc(c.art)}` : classArt(c.class);
  },
};

views.builds = {
  wide: true,
  html: () => `<h1 class="away">Builds</h1><section class="win"><h2 class="win-title">Builds</h2><div class="win-body" id="bd-list" data-keep="builds"></div></section>
    <div class="bd-portrait middle"><img id="bd-art" alt=""></div><section class="win bd-sheet"><h2 class="win-title" id="bd-title" tabindex="-1"></h2><div class="win-body" id="bd-sheet" data-keep="build"></div></section>`,
  show(keep) { if (!keep) { builds.look = null; builds.making = null; } builds.draw(); },
};

// The first launch: one question, nothing else on the screen
views.characters = {
  html: () => { const cls = app.over.classes.find(c => c === "Druid") ?? app.over.classes[0]; return `<div class="bd-portrait"><img id="bd-art" src="${classArt(cls)}" alt=""></div>
    <section class="bd-hello"><h1>Who are you playing?</h1><p>Exulux keeps your characters on this computer, and tells you what to take next from the start of the campaign to the endgame.</p>${builds.form(false, cls)}</section>`; },
};

const showSheet = () => { builds.draw(); const h = $("bd-title"); h.focus({ preventScroll: true }); if (innerWidth <= 1150) h.scrollIntoView(); };
actions.look = id => { builds.look = id; builds.making = null; showSheet(); };
actions.make = what => { builds.making = what; showSheet(); };
actions.rename = (_, form) => change("update", { name: new FormData(form).get("name") }, "Renamed");
actions["copy-build"] = async v => {
  document.body.setAttribute("aria-busy", "true");
  try {
    await send("create", { name: `${v.name.slice(0, 35)} copy`, plan: true, copy: v.id });
    app.me = null; app.live = null; builds.look = null;
    await refresh(); say("This is the copy. Change it as you like.");
  } catch (e) { say(e.message, true); } finally { document.body.removeAttribute("aria-busy"); }
};
actions.aim = guide => change("update", { guide }, guide ? "Following this build" : "Following no build any more");
actions.open = async v => { await switchTo(v.id); location.hash = "now"; };
actions.create = async (_, form) => {
  const d = new FormData(form), plan = !!form.dataset.plan;
  document.body.setAttribute("aria-busy", "true");
  try {
    const text = d.get("text").trim() || (await d.get("file").text()).trim(), follows = d.get("follows");
    await send("create", { name: d.get("name"), plan, class: d.get("class"), ...(text && { text }), ...(follows && { guide: { plan: +follows } }) });
    app.me = null; app.live = null; builds.making = builds.look = null;
    location.hash = plan ? "character" : "now";
    await refresh(); live.update();
  } catch (e) { say(e.message, true); } finally { document.body.removeAttribute("aria-busy"); }
};
actions.import = async (_, form) => { if (await change("import", { text: new FormData(form).get("text") }, "Imported")) location.hash = "character"; };
actions.delete = async (_, form) => {
  if (new FormData(form).get("confirm").trim() !== app.me.name) return say("The name does not match.", true);
  try { await send("delete"); app.me = null; app.live = null; builds.look = null; await refresh(); say("Deleted"); } catch (e) { say(e.message, true); }
};
document.addEventListener("change", e => {
  if (e.target.name === "class" && e.target.closest("#create")) {
    $("bd-art").src = classArt(e.target.value);
    if ($("bd-follow")) $("bd-follow").innerHTML = builds.follow(e.target.value);
  }
  if (e.target.closest("#bd-aim")) actions.aim(e.target.value ? { plan: +e.target.value } : null);
});
