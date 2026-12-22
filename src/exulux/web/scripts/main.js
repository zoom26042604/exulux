// Application frame: character header, navigation, and dispatch of actions.
const TABS = [["now", "Now"], ["campaign", "Campaign"], ["character", "Character"], ["gear", "Inventory"], ["gems", "Skills"], ["passives", "Passives"], ["builds", "Builds"], ["guide", "Guide"], ["settings", "Settings"]];
const newVersion = () => app.release?.version ? act("update-show", `Exulux ${esc(app.release.version)} is out`, undefined, "link") : "";
// True for pages shown without a character header
const alone = () => app.view === "characters" || !app.me;
// The guide also works before the first character
const reading = () => !app.me && app.view === "guide";
const zone = () => app.live?.scene ? `, in ${app.live.scene}` : "";

function frame() {
  if (alone()) {
    if (reading()) return `<main id="main" class="stage" tabindex="-1">${views.guide.html()}</main>`;
    return `<div class="old"><main id="main" tabindex="-1">${app.me || app.release?.version ? `<p class="row">${app.me ? act("open", `Back to ${esc(app.me.name)}`, { id: app.me.id }, "link") : ""}${newVersion()}</p>` : ""}${views.characters.html()}</main></div>`;
  }
  const m = app.me, s = stage(), l = app.over.league, view = views[app.view], hero = m.plan && heroes().find(c => c.class === m.class);
  const tab = ([id, label]) => `<li><a href="#${id}"${id === app.view ? ' aria-current="page"' : ""}>${label}</a></li>`;
  // Links that come with the page: back to the character from a build, a new version, a game patch newer than the numbers
  const notes = [hero ? act("open", `Back to ${esc(hero.name)}`, { id: hero.id }, "link") : "", newVersion(),
    l.late ? `<strong class="down">A game patch came out after Path of Building's data, so some numbers may be out of date.</strong>` : ""].filter(Boolean);
  return `<a class="skip" href="#main">Skip to the page</a><header class="top">
    <a class="who" href="#characters" title="All characters">${m.art ? `<img src="${ASSETS}/art/${esc(m.art)}" alt="" width="40" height="40">` : ""}<span><b>${esc(m.name)}</b><small>${esc(s.ascendancy || s.class)}, level ${m.level}<span id="zone">${esc(zone())}</span></small></span></a>
    ${m.level < 100 && !m.plan ? `<button class="btn" id="up" data-act="level" data-v="${m.level + 1}" aria-label="I am level ${m.level + 1}" title="I am level ${m.level + 1}">+1</button>` : ""}
    <nav class="tabs" aria-label="Pages"><ul>${TABS.slice(0, -2).map(tab).join("")}</ul><ul>${TABS.slice(-2).map(tab).join("")}</ul></nav></header>
    ${view.wide ? `<main id="main" class="stage" tabindex="-1">${view.html()}</main>` : `<div class="old"><main id="main" tabindex="-1">${notes.length ? `<p class="row">${notes.join("")}</p>` : ""}${view.html()}</main></div>`}${hud.html()}`;
}

// `keep`: same page, so we keep the scroll, the active button and the position in the tree
function draw(keep) {
  const on = document.activeElement, focus = on?.dataset, y = scrollY;
  details.hide(true);
  $("app").innerHTML = frame();
  document.title = alone() ? "Exulux" : `${app.me.name}, ${TABS.find(([id]) => id === app.view)[1]}`;
  document.body.toggleAttribute("data-fits", reading() || !alone() && !!views[app.view].wide); // a page as high as the window: only its panels scroll
  if (reading()) views.guide.show();
  if (alone()) return;
  const view = views[app.view];
  view.start?.(); view.show?.(keep); hud.start();
  if (!keep) return;
  scrollTo(0, y);
  const same = (focus?.act || on?.matches("select, input[id]")) && panels.find(document, { act: focus.act, v: focus.v, id: on.id });
  if (same) return same.focus({ preventScroll: true });
  const key = focus && ["act", "rewardCheck", "stagePick"].find(k => focus[k]);
  if (key) [...document.querySelectorAll(`[data-${key.replace(/[A-Z]/g, c => "-" + c.toLowerCase())}]`)].find(e => e.dataset[key] === focus[key])?.focus({ preventScroll: true });
}

async function refresh() {
  app.over = await request("overview");
  size.show(app.over.size);
  if (app.over.current == null) { app.me = null; return draw(); }
  const same = app.me?.id === app.over.current;
  app.me = { id: app.over.current };
  app.me = await read("character");
  app.me.class = app.me.stage.class;
  Object.assign(B, { stage: app.me.stage, gems: { ...B.gems, ...app.me.gems }, art: app.me.art });
  state.alloc = new Map(stage().nodes.map(n => [n.id, n]));
  for (const id of state.alloc.keys()) state.planned.delete(id);
  if (!same) state.planned = new Set();
  draw(same);
}

const asked = () => views[location.hash.slice(1)] ? location.hash.slice(1) : "now";
addEventListener("hashchange", () => {
  if (location.hash === "#main") return;
  app.view = asked(); rollEditor.open = false;
  if (app.view !== "gear") runeEditor.open = false;
  draw(); scrollTo(0, 0);
});
document.addEventListener("click", e => {
  const skip = e.target.closest(".skip");
  if (skip) { e.preventDefault(); return $("main").focus(); }
  const b = e.target.closest("[data-act]");
  if (!b) return;
  e.preventDefault();
  if (document.body.hasAttribute("aria-busy")) return;
  const act = hud.act(), done = actions[b.dataset.act](b.dataset.v === undefined ? undefined : JSON.parse(b.dataset.v), b);
  Promise.resolve(done).finally(() => { if (app.me && hud.act() !== act) hud.sync(); });
});
document.addEventListener("submit", e => { e.preventDefault(); if (e.target.dataset.form) actions[e.target.dataset.form](undefined, e.target); });
async function switchTo(id) {
  if (id === app.me?.id) return;
  await request("select", { id });
  app.live = null; items.found = null; items.text = "";
  await refresh(); live.update();
}
actions.level = level => change("update", { level }, level > app.me.level ? `Level ${level}. You have a point to spend.` : `Back to level ${level}`);

document.body.insertAdjacentHTML("beforeend", "<div class=\"old\" id=\"over\"><aside id=\"update\" aria-label=\"New version\" hidden></aside></div><p id=\"message\" role=\"status\" hidden></p>");
$("over").append(details.box);
app.view = asked();
refresh().then(() => live.update()).catch(e => { $("app").innerHTML = `<main><h1>Exulux did not start</h1><p>${esc(e.message)}</p></main>`; });
setInterval(() => live.update(), 5000);
updates.look().then(() => { if (app.release?.updated) say(`Exulux is now ${app.release.updated}`); });
