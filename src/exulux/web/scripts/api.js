// Échanges avec le serveur local, et outils communs aux vues.
// Une vue = { html(), show?(keep) }. Un bouton `data-act="nom" data-v='{json}'` appelle actions.nom(valeur, élément).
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

// Envoie un changement, puis remet la page à jour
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
const effect = (dps, ehp) => `<span class="effect">${gain(dps, "damage")} ${gain(ehp, "survival")}${
  !gain(dps, "") && !gain(ehp, "") ? "<small>No gain that Path of Building can measure</small>" : ""}</span>`;
const options = (list, chosen) => list.map(([v, label]) => `<option value="${esc(v)}"${v === chosen ? " selected" : ""}>${esc(label)}</option>`).join("");

// Partie calculée en arrière-plan : le reste de la page s'affiche sans l'attendre
async function fill(id, what, html) {
  const asked = app.me;
  try {
    const data = await read(what);
    if (asked === app.me && $(id)) $(id).innerHTML = html(data);
    return data;
  } catch (e) { if ($(id)) $(id).innerHTML = `<p class="down">${esc(e.message)}</p>`; }
}
