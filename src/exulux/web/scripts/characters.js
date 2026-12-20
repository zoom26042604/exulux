// "All characters": every character played, and how to add one. This page works without an open character.
views.characters = {
  html: () => heroes().length ? `<section><h1>My characters</h1><ul class="tiles">${heroes().map(tile).join("")}</ul></section>
      <section id="new"><h2>New character</h2><p class="wide">Your other characters stay as they are.</p>${creation(false)}</section>`
    : `<section id="new"><h1>Who are you playing?</h1><p class="wide">Exulux keeps your characters on this computer, and tells you what to take next from the start of the campaign to the endgame. New here? <a class="link" href="#guide">Read how it works</a></p>${creation(false)}</section>`,
};
