// Textes du guide : explication, façon de jouer, quêtes.
const guide = {
  verdict: (kind, title, points) => points?.length ? `<div class="${kind}"><h3>${title}</h3>${bullets(points)}</div>` : "",

  overview: () => `<section id="overview" class="overview"><div><h2>How the build works</h2>${B.overview.map(x => `<p>${rich(x)}</p>`).join("")}</div>
    <div class="verdict">${guide.verdict("good", "Good at", B.strengths)}${guide.verdict("bad", "Watch out for", B.weaknesses)}</div></section>`,

  play: () => `<section id="play"><h2>How to play it</h2><ol class="rotation">${B.rotation.map(x => `<li><p>${rich(x)}</p></li>`).join("")}</ol></section>`,

  quests() {
    if (!B.quests?.length) return "";
    const acts = [...new Set(B.quests.map(q => q.act))];
    const tracked = B.quests.some(q => "done" in q); // personnage réel : on sait ce qui est déjà obtenu
    return `<section id="quests"><h2>${tracked ? "Campaign rewards" : "Quest rewards to pick"}</h2><div class="quests">${acts.map(a => `<div><h3>${esc(a)}</h3><dl>${B.quests.filter(q => q.act === a).map(q =>
      `<div><dt>${esc(q.reward)}</dt><dd>${q.done === false ? `<strong>Still to get.</strong> ` : ""}${esc(q.place)}</dd></div>`).join("")}</dl></div>`).join("")}</div></section>`;
  },
};
