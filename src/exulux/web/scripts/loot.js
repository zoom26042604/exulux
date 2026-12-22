// What helps to find the gear of the build in game: a text for the search box of vendors, and a loot filter.
const loot = {
  aim: "<p>Aim for a build first: both are made from the gear to aim for.</p><p><a class=\"gbtn gr-link\" href=\"#builds\">Choose a build</a></p>",
  searches: r => r.searches.map(x => `<div class="gr-search"><h2 class="ghead">${esc(x.label)}</h2>
    <div><input readonly value="${esc(x.text)}" aria-label="Search text for ${esc(x.label.toLowerCase())}">${act("copy", "Copy", x.text, "gbtn on")}</div>${x.missed.length ? `<p>Left out to fit in the box: ${esc(x.missed.join(", ").replaceAll("#", "N"))}.</p>` : ""}</div>`).join(""),
  vendor() {
    const how = `<h2 class="win-title">How to use it</h2><div class="win-body"><p>Paste it in the search box of a vendor or of your stash: the magic and rare items of the right kind with a modifier this build wants light up. The rest stays dark.</p><p>It looks for the kind of modifier, not its value: check the roll on the item. In game, the box takes 250 characters.</p></div>`;
    return [`<h1 class="win-title">Vendor search</h1>${!goal.follows() ? this.aim : bag.part("vendor", () => read("vendor-search"), r => r.searches.length ? `<p>${r.act ? `For what this build wants by the end of act ${r.act}.` : "For what the complete build wants."}</p>${this.searches(r)}` : "<p>This build has no magic or rare item to look for.</p>")}`, how];
  },
  filter() {
    return [`<h1 class="win-title">Loot filter</h1>${!goal.follows() ? this.aim : `<p>Exulux saves a filter named Exulux that makes the bases and runes of this build stand out, act by act, then keeps the filter you use now for everything else.</p>${bag.part("filters", () => read("filters"), list => `<form data-form="loot" class="gr-form"><label>Then keep <select name="base" id="loot-base">${options([...list.map(f => [f.id, f.name]), ["", "Nothing else: the game shows the rest as usual"]], list[0]?.id ?? "")}</select></label><p><button class="gbtn on">Save the loot filter</button></p></form>`)}`}`,
      `<h2 class="win-title">In game</h2><div class="win-body"><p>Options, Game, Item Filter, then choose Exulux.</p><p>Filters chosen on the website are only here once the game has downloaded them. Save again after you change your build or your filter.</p></div>`];
  },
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
