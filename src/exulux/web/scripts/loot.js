// The loot filters: the page of the one for all characters, and the tool of Inventory for the one of a build.
const loot = {
  aim: "<p>Aim for a build first: it is made from the gear to aim for.</p><p><a class=\"gbtn gr-link\" href=\"#builds\">Choose a build</a></p>",
  legend: looks => `<ul class="gr-looks">${looks.map(x => `<li style="color:${x.text};border-color:${x.border};background:${x.ground}">${esc(x.label)}</li>`).join("")}</ul>`,
  async draw() {
    let html;
    try { const { looks } = await read("filters"); html = this.legend(looks.filter(x => !["build", "magic"].includes(x.name)).map(x => x.name === "rare" ? { ...x, label: "Rares that stand out, jewels" } : x)); } // two looks need a build
    catch (e) { html = `<p class="down">${esc(e.message)}</p>`; }
    if ($("lt-looks")) $("lt-looks").innerHTML = html;
  },
  filter() {
    return [`<h1 class="win-title">Loot filter of this build</h1>${!goal.follows() ? this.aim : `<p>Exulux saves a filter named Exulux, made for this build and changing with each act: its bases and runes stand out most, then the kind of gear it wears.</p>${bag.part("filters", () => read("filters"), ({ list, looks, own }) => `<form data-form="loot" class="gr-form"><label>For everything else <select name="base" id="loot-base">${options([...own ? [["own", "Exulux: shows what is worth it, hides the rest"]] : [], ...list.map(f => [f.id, `Keep ${f.name}`]), ["", "Nothing: the game shows the rest as usual"]], own ? "own" : list[0]?.id ?? "")}</select></label><p><button class="gbtn on">Save the loot filter</button></p></form>${own ? `<h2 class="ghead">Colours of the Exulux filter</h2>${this.legend(looks)}` : ""}`)}`}`,
      `<h2 class="win-title">In game</h2><div class="win-body"><p>Options, Game, Item Filter, then choose Exulux. If you use it already, reload it there.</p><p>The Exulux filter never hides currency, gems, runes, maps or uniques. After the campaign it hides the gear this build does not use.</p><p>One filter for all your characters is in <a href="#loot">Loot filter</a>.</p><p>Filters from the website are only here once the game has downloaded them. Save again after you change your build or your filter.</p></div>`];
  },
};
actions["general-filter"] = async () => {
  try { say(`Saved ${(await send("general-filter")).path}. Choose Exulux for all in the game's options.`); } catch (e) { say(e.message, true); }
};
actions.loot = async (_, form) => {
  document.body.setAttribute("aria-busy", "true");
  say("Saving the loot filter: Exulux prepares the gear of every act");
  try {
    const done = await send("loot-filter", { base: new FormData(form).get("base") });
    say(`Saved ${done.path}. Choose Exulux in the game's options.`);
  } catch (e) { say(e.message, true); }
  finally { document.body.removeAttribute("aria-busy"); }
};
actions["loot-copy"] = async () => {
  try {
    const answer = await fetch("/app/files/loot.filter");
    if (!answer.ok) throw new Error((await answer.json()).error);
    await navigator.clipboard.writeText(await answer.text());
    say("Copied. Paste it in a new filter on the website of the game.");
  } catch (e) { say(e.message, true); }
};
views.loot = {
  html: () => `<h1 class="away">Loot filter</h1>
    <section class="win tl-side"><h2 class="win-title">Use it in game</h2><div class="win-body"><ol>
      <li>Save it in the game's folder, or download it and move it there: Documents\\My Games\\Path of Exile 2.</li>
      <li>In game, open Options, Game, Item Filter.</li>
      <li>Reload the list, then choose “Exulux for all”.</li></ol>
      <p>To keep it in your account instead, copy its text into a new Path of Exile 2 filter on the website of the game.</p></div></section>
    <section class="win middle tl-main"><h2 class="win-title">One filter for all your characters</h2><div class="win-body" data-keep="loot">
      <p>It works for every class and follows the area you are in. You do not need to change it between characters or acts.</p>
      <p class="tl-do"><a class="gbtn on" href="/app/files/loot.filter" download>Download</a>${act("general-filter", "Save in the game's folder", undefined, "gbtn")}${act("loot-copy", "Copy the text", undefined, "gbtn")}</p>
      <div class="tl-two"><div><h2 class="ghead">During the campaign</h2><p>Every rare stands out and magic gear is shown. White gear is hidden, unless it is worth salvaging, and so are flasks too weak for the act.</p></div>
        <div><h2 class="ghead">In maps</h2><p>Rares stay, and the ones that rolled well stand out. White and magic gear is hidden, unless its sockets or quality are exceptional.</p></div></div>
      <p>Currency, gems, runes, maps and uniques are never hidden.</p>
      <h2 class="ghead">Colours</h2><div id="lt-looks"><p class="loading">Reading the colours</p></div></div></section>`,
  show: () => loot.draw(),
};
