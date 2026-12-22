// Exchanges with the local server, and tools shared by the views.
// A view = { html(), show?(keep) }. A button `data-act="name" data-v='{json}'` calls actions.name(value, element).
const app = { over: null, me: null, live: null, release: null, view: "now" };
const actions = {}, views = {};

async function request(path, body) {
  let answer;
  try {
    answer = await fetch(`/api/${path}`, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("Exulux is not running any more. Close this window and open it again."); }
  const data = await answer.json();
  if (!answer.ok) throw new Error(data.error);
  return data;
}
const read = what => request(`${what}?id=${app.me?.id ?? app.over?.current ?? 0}`);
const send = (what, body = {}) => request(what, { id: app.me?.id ?? 0, ...body });

let messageTimer;
function say(text, bad) {
  const box = $("message");
  box.textContent = text; box.className = bad ? "bad" : ""; box.hidden = false;
  clearTimeout(messageTimer);
  messageTimer = setTimeout(() => { box.hidden = true; }, bad ? 12000 : 4000);
}

// Sends a change, then updates the page
async function change(what, body, done) {
  document.body.setAttribute("aria-busy", "true");
  try { await send(what, body); await refresh(); if (done) say(done); return true; }
  catch (e) { say(e.message, true); return false; }
  finally { document.body.removeAttribute("aria-busy"); }
}

const value = v => esc(JSON.stringify(v));
const act = (name, label, v, kind = "button") => `<button class="${kind}" data-act="${name}"${v === undefined ? "" : ` data-v="${value(v)}"`}>${label}</button>`;
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const percent = x => `${x > 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(Math.abs(x) < .1 ? 1 : 0)}%`;
const gain = (x, what) => Math.abs(x ?? 0) < .0005 ? "" : `<span class="${x > 0 ? "up" : "down"}">${percent(x)} ${what}</span>`;
// From the lowest roll to the highest: "+31 to 36% damage"
const span = (low, high, what) => {
  const [a, b] = [low, high].sort((x, y) => Math.abs(x) - Math.abs(y)), from = percent(a), to = percent(b);
  return from === to || a * b <= 0 ? gain(b, what) : `<span class="${b > 0 ? "up" : "down"}">${from.slice(0, -1)} to ${to.slice(1)} ${what}</span>`;
};
const effects = (low, high) => `<span class="effect">${span(low.dps, high.dps, "damage")} ${span(low.ehp, high.ehp, "survival")}</span>`;
const effect = (dps, ehp) => `<span class="effect">${gain(dps, "damage")} ${gain(ehp, "survival")}${
  !gain(dps, "") && !gain(ehp, "") ? "<small>No gain that Path of Building can measure</small>" : ""}</span>`;
// What the numbers assume about the fight, with a way to change it
const counted = () => {
  const when = (app.me.conditions ?? []).map(c => app.over.conditions[c]?.toLowerCase()).filter(Boolean);
  return `<p class="hint wide">Counted against ${esc((app.over.enemies?.[app.me.enemy] ?? "bosses").toLowerCase())}${when.length ? `, when ${esc(when.join(", "))}` : ""}. <a href="#settings">Change</a></p>`;
};
const options = (list, chosen) => list.map(([v, label]) => `<option value="${esc(v)}"${v === chosen ? " selected" : ""}>${esc(label)}</option>`).join("");

// A part folded away. The page is drawn again at each change, so what the player opened is remembered here.
const folds = new Set();
const fold = (key, label, html) => `<details class="fold" data-fold="${key}"${folds.has(key) ? " open" : ""}><summary>${label}</summary>${html}</details>`;
document.addEventListener("toggle", e => { const key = e.target.dataset?.fold; if (key) folds[e.target.open ? "add" : "delete"](key); }, true);

// Part calculated in the background: the rest of the page shows without waiting for it
async function fill(id, what, html) {
  const asked = app.me;
  try {
    const data = await read(what);
    if (asked === app.me && $(id)) $(id).innerHTML = html(data);
    return data;
  } catch (e) { if ($(id)) $(id).innerHTML = `<p class="down">${esc(e.message)}</p>`; }
}
