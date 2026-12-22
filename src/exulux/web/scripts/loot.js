// What helps to find the gear of the build in game: a text for the search box of vendors, and a loot filter.
const loot = {
  aim: "<p>Aim for a build first: both are made from the gear to aim for.</p><p><a class=\"gbtn gr-link\" href=\"#builds\">Choose a build</a></p>",
  searches: r => r.searches.map(x => `<div class="gr-search"><h2 class="ghead">${esc(x.label)}</h2>
    <div><input readonly value="${esc(x.text)}" aria-label="Search text for ${esc(x.label.toLowerCase())}">${act("copy", "Copy", x.text, "gbtn on")}</div>${x.missed.length ? `<p>Left out to fit in the box: ${esc(x.missed.join(", ").replaceAll("#", "N"))}.</p>` : ""}</div>`).join(""),
  vendor() {
    const how = `<h2 class="win-title">How to use it</h2><div class="win-body"><p>Paste it in the search box of a vendor or of your stash: the magic and rare items of the right kind with a modifier this build wants light up. The rest stays dark.</p><p>It looks for the kind of modifier, not its value: check the roll on the item. In game, the box takes 250 characters.</p></div>`;
    return [`<h1 class="win-title">Vendor search</h1>${!goal.follows() ? this.aim : bag.part("vendor", () => read("vendor-search"), r => r.searches.length ? `<p>${r.act ? `For what this build wants by the end of act ${r.act}.` : "For what the complete build wants."}</p>${this.searches(r)}` : "<p>This build has no magic or rare item to look for.</p>")}`, how];
  },
  general: () => `<h2 class="ghead">For all your characters</h2><p>One filter for every class. It shows all rares, and hides white and magic gear once the campaign is over.</p><p>${act("general-filter", "Save the filter for all", undefined, "gbtn on")}</p>`,
  filter() {
    return [`<h1 class="win-title">Loot filter</h1>${this.general()}${!goal.follows() ? this.aim : `<h2 class="ghead">For this build</h2><p>Exulux saves a filter named Exulux, made for this build and changing with each act: its bases and runes stand out most, then the kind of gear it wears.</p>${bag.part("filters", () => read("filters"), ({ list, looks, own }) => `<form data-form="loot" class="gr-form"><label>For everything else <select name="base" id="loot-base">${options([...own ? [["own", "Exulux: shows what is worth it, hides the rest"]] : [], ...list.map(f => [f.id, `Keep ${f.name}`]), ["", "Nothing: the game shows the rest as usual"]], own ? "own" : list[0]?.id ?? "")}</select></label><p><button class="gbtn on">Save the loot filter</button></p></form>${own ? `<h2 class="ghead">Colours of the Exulux filter</h2><ul class="gr-looks">${looks.map(x => `<li style="color:${x.text};border-color:${x.border};background:${x.ground}">${esc(x.label)}</li>`).join("")}</ul>` : ""}`)}`}`,
      `<h2 class="win-title">In game</h2><div class="win-body"><p>Options, Game, Item Filter, then choose Exulux, or Exulux for all. If you use it already, reload it there.</p><p>The Exulux filters never hide currency, gems, runes, maps or uniques. After the campaign the one of a build hides the gear this build does not use.</p><p>Filters from the website are only here once the game has downloaded them. Save again after you change your build or your filter.</p></div>`];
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
actions.copy = async (text, button) => {
  try { await navigator.clipboard.writeText(text); say("Copied. Paste it in the game with Ctrl+V."); }
  catch { button.previousElementSibling?.select(); say("Select the text and copy it with Ctrl+C.", true); }
};
