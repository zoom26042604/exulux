// "Merchants": texts for the search box of vendors, made from the gear the build aims for in the chosen act.
const merchants = {
  turn: 0,
  searches: r => r.searches.map(x => `<div class="gr-search"><h2 class="ghead">${esc(x.label)}</h2>
    <div><input readonly value="${esc(x.text)}" aria-label="Search text for ${esc(x.label.toLowerCase())}">${act("copy", "Copy", x.text, "gbtn on")}</div>${x.missed.length ? `<p>Left out to fit in the box: ${esc(x.missed.join(", ").replaceAll("#", "N"))}.</p>` : ""}</div>`).join(""),
  async draw() {
    if (!$("mc-text")) return;
    goal.reset(); // another character may have been opened since
    const turn = ++this.turn, say = html => { if (turn === this.turn && $("mc-text")) $("mc-text").innerHTML = html; };
    if (!goal.follows()) return say(`<p>Choose a build to follow first: the texts are made from the gear it aims for.</p><p><a class="gbtn gr-link" href="#builds">Choose a build</a></p>`);
    const at = hud.act(), name = esc(app.me.plan ? app.me.name : app.me.target.name);
    say(`<p class="loading">Preparing the texts</p>`);
    try {
      const r = await request(`vendor-search?id=${app.me.id}&act=${at}`);
      say(`<p>${at ? `For what ${name} wants by the end of act ${at}.` : `For what ${name} wants once it is complete.`} Choose another act at the bottom of the window.</p>${r.searches.length ? this.searches(r) : "<p>This build has no magic or rare item to look for here.</p>"}`);
    } catch (e) { say(`<p class="down">${esc(e.message)}</p>`); }
  },
};
views.merchants = {
  html: () => `<h1 class="away">Merchants</h1>
    <section class="win tl-side"><h2 class="win-title">How to use it</h2><div class="win-body"><ol>
      <li>Copy a text.</li><li>Open a merchant, or your stash.</li><li>Paste it in the search box with Ctrl+V.</li></ol>
      <p>The magic and rare items of that kind with a modifier your build wants light up. The rest stays dark.</p>
      <p>It looks for the kind of modifier, not its value, so check the roll on the item.</p></div></section>
    <section class="win middle tl-main"><h2 class="win-title">What to look for at merchants</h2><div class="win-body" id="mc-text" data-keep="merchants"></div></section>`,
  show: () => merchants.draw(),
};
actions.copy = async (text, button) => {
  try { await navigator.clipboard.writeText(text); say("Copied. Paste it in the game with Ctrl+V."); }
  catch { button.previousElementSibling?.select(); say("Select the text and copy it with Ctrl+C.", true); }
};
