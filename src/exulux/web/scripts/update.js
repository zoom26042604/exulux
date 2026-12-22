// New version of Exulux: says it is out, and installs it when the player agrees.
const updates = {
  later: false, timer: null,

  mb: bytes => bytes < 1e7 ? (bytes / 1e6).toFixed(1) : Math.round(bytes / 1e6),

  html() {
    const r = app.release, u = r?.update;
    if (!r?.version || this.later && ["idle", "ready", "failed"].includes(u.step)) return "";
    const title = `<h2>Exulux ${esc(r.version)} is out</h2>`;
    if (u.step === "ready") return `${title}<p>It is ready. Exulux closes and opens again in a few seconds. Otherwise it is installed the next time you open Exulux.</p>
      <p class="row">${act("update-restart", "Restart Exulux")}${act("update-later", "Later", undefined, "link")}</p>`;
    if (u.step === "install") return `${title}<p>Exulux closes, then opens again by itself.</p>`;
    if (u.step === "download") return `${title}<p><progress max="${u.size}" value="${u.done}" aria-label="Download"></progress></p>
      <p class="row"><span>${this.mb(u.done)} of ${this.mb(u.size)} MB</span>${act("update-cancel", "Cancel", undefined, "link")}</p>`;
    const page = `<a class="${r.possible ? "link" : "gbtn"}" href="${esc(r.url)}" target="_blank" rel="noopener">${r.possible ? "Everything new" : "Open the download page"}</a>`;
    return `${title}${u.step === "failed" ? `<p class="down">${esc(u.error)}</p>` : r.notes.length ? `<details><summary>What is new</summary><ul>${r.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></details>` : ""}
      ${r.possible ? "<p>Only what changed is downloaded. Your characters stay as they are.</p>" : ""}
      <p class="row">${r.possible ? act("update-start", u.step === "failed" ? "Try again" : r.weight ? `Install it (${this.mb(r.weight)} MB)` : "Install it") : ""}${page}${act("update-later", "Later", undefined, "link")}</p>`;
  },

  draw() {
    const html = this.html(), box = $("update");
    box.hidden = !html;
    if (this.shown !== html) box.innerHTML = this.shown = html;
  },

  async look(now) {
    clearTimeout(this.timer);
    const before = app.release?.version;
    try {
      app.release = await (now ? request("release", { now }) : request("release"));
      this.draw();
      // The link at the top of the page. Not while the player is typing
      if (app.over && app.release.version !== before && !document.activeElement?.matches("input, select, textarea")) draw(true);
    } catch (e) {
      if (now) throw e; // otherwise Exulux is closing, or the next try will tell
    }
    // Often during a download, otherwise every hour: the server itself asks GitHub less often
    this.timer = setTimeout(() => this.look(), app.release?.update?.step === "download" ? 500 : app.release?.possible && !app.release.weight ? 1500 : 3600e3);
  },
};
actions["update-start"] = async () => {
  try { await request("update-start", {}); await updates.look(); } catch (e) { say(e.message, true); }
};
actions["update-cancel"] = async () => { await request("update-cancel", {}); setTimeout(() => updates.look(), 400); };
actions["update-restart"] = async () => { try { await request("update-restart", {}); } catch (e) { say(e.message, true); } };
actions["update-later"] = () => { updates.later = true; updates.draw(); };
actions["update-show"] = () => { updates.later = false; updates.draw(); $("update").querySelector("button, a")?.focus(); };
actions["update-look"] = async () => {
  try {
    updates.later = false;
    await updates.look(true);
    if (!app.release.version) say("You have the latest version");
  } catch (e) { say(e.message, true); }
};
