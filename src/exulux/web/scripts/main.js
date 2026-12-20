// Application frame: character header, navigation, and dispatch of actions.
const TABS = [["now", "Now"], ["campaign", "Campaign"], ["passives", "Passives"], ["gems", "Gems"], ["gear", "Gear"], ["character", "Character"], ["builds", "Builds"], ["guide", "Guide"], ["settings", "Settings"]];
const newVersion = () => app.release?.version ? act("update-show", `Exulux ${esc(app.release.version)} is out`, undefined, "link") : "";
// True for pages shown without a character header
const alone = () => app.view === "characters" || !app.me;

function frame() {
  if (alone()) {
    const guide = !app.me && app.view === "guide";
    return `<main id="main" tabindex="-1">${app.me || guide || app.release?.version ? `<p class="row">${app.me ? act("open", `Back to ${esc(app.me.name)}`, { id: app.me.id }, "link")
      : guide ? `<a class="link" href="#characters">Create a character</a>` : ""}${newVersion()}</p>` : ""}${views[guide ? "guide" : "characters"].html()}</main>`;
  }
  const m = app.me, s = stage(), l = app.over.league, p = m.points, hero = m.plan && heroes().find(c => c.class === m.class);
  return `<a class="skip" href="#main">Skip to the page</a><header class="top me${app.view === "now" ? "" : " slim"}">${m.art ? `<img class="art" src="${ASSETS}/art/${esc(m.art)}" alt="" width="1100" height="1100">` : ""}
    <div class="intro"><p class="row"><a class="link" href="#characters">All characters</a>${hero ? act("open", `Back to ${esc(hero.name)}`, { id: hero.id }, "link") : ""}${newVersion()}</p>
      <h1>${esc(m.name)}</h1><p class="who">${esc([s.ascendancy, s.class].filter(Boolean).join(" "))}, level ${m.level}${m.plan ? ", a build you are planning" : ""}</p>
      <p id="zone">${app.live?.scene ? `In ${esc(app.live.scene)}` : ""}</p>
      <p class="row">${m.level < 100 && !m.plan ? act("level", `I am level ${m.level + 1}`, m.level + 1) : ""}${m.level > 1 && !m.plan ? act("level", `Back to level ${m.level - 1}`, m.level - 1, "link") : ""}${p.free > 0 ? `<span class="up">${plural(p.free, "passive point")} to spend</span>` : ""}</p>
      <p class="age${l.late ? " late" : ""}">${esc(l.name)}, version ${esc(l.gameVersion)}.${l.late ? " <strong>A game patch came out after Path of Building's data, so some numbers may be out of date.</strong>" : ""}</p></div></header>
    <nav class="tabs" aria-label="Pages"><ul>${TABS.map(([id, label]) => `<li${id === "guide" ? " class=\"apart\"" : ""}><a href="#${id}"${id === app.view ? ' aria-current="page"' : ""}>${label}</a></li>`).join("")}</ul></nav>
    <main id="main" tabindex="-1">${views[app.view].html()}</main>`;
}

// `keep`: same page, so we keep the scroll, the active button and the position in the tree
function draw(keep) {
  const focus = document.activeElement?.dataset, y = scrollY;
  details.hide(true);
  $("app").innerHTML = frame();
  document.title = alone() ? "Exulux" : `${app.me.name}, ${TABS.find(([id]) => id === app.view)[1]}`;
  if (alone()) return;
  const view = views[app.view];
  view.start?.(); view.show?.(keep);
  const tab = document.querySelector(".tabs [aria-current]"), bar = tab.closest("nav"), r = tab.getBoundingClientRect();
  bar.scrollLeft += r.left - (innerWidth - r.width) / 2;
  if (!keep) return;
  scrollTo(0, y);
  const key = focus && ["act", "rewardCheck", "stagePick"].find(k => focus[k]);
  if (key) [...document.querySelectorAll(`[data-${key.replace(/[A-Z]/g, c => "-" + c.toLowerCase())}]`)].find(e => e.dataset[key] === focus[key])?.focus({ preventScroll: true });
}

async function refresh() {
  app.over = await request("overview");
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
  if (app.view !== "character") runeEditor.open = false;
  draw(); scrollTo(0, alone() ? 0 : Math.min(scrollY, $("main")?.offsetTop ?? 0));
});
document.addEventListener("click", e => {
  const skip = e.target.closest(".skip");
  if (skip) { e.preventDefault(); return $("main").focus(); }
  const b = e.target.closest("[data-act]");
  if (!b) return;
  e.preventDefault();
  if (!document.body.hasAttribute("aria-busy")) actions[b.dataset.act](b.dataset.v === undefined ? undefined : JSON.parse(b.dataset.v), b);
});
document.addEventListener("submit", e => { e.preventDefault(); if (e.target.dataset.form) actions[e.target.dataset.form](undefined, e.target); });
async function switchTo(id) {
  if (id === app.me?.id) return;
  await request("select", { id });
  app.live = null; items.found = null; items.text = "";
  await refresh(); live.update();
}
actions.level = level => change("update", { level }, level > app.me.level ? `Level ${level}. You have a point to spend.` : `Back to level ${level}`);

document.body.append(details.box);
document.body.insertAdjacentHTML("beforeend", "<aside id=\"update\" aria-label=\"New version\" hidden></aside><p id=\"message\" role=\"status\" hidden></p>");
app.view = asked();
refresh().then(() => live.update()).catch(e => { $("app").innerHTML = `<main><h1>Exulux did not start</h1><p>${esc(e.message)}</p></main>`; });
setInterval(() => live.update(), 5000);
updates.look().then(() => { if (app.release?.updated) say(`Exulux is now ${app.release.updated}`); });
