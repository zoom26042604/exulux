// Entête et navigation entre les étapes du build.
const header = {
  html() {
    const l = B.league, day = d => new Date(d + "T12:00").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
    const age = l.end ? `${esc(l.name)} ended on ${day(l.end)}. This page is kept as it was.`
      : `${esc(l.name)}, version ${esc(l.gameVersion)}. Numbers from Path of Building data of ${day(l.pobDate)}.`;
    const last = B.stages.at(-1);
    return `<header class="top">
      ${B.art ? `<img class="art" src="${ASSETS}/art/${esc(B.art)}" alt="" width="1100" height="1100">` : ""}
      <div class="intro"><a class="back" href="../../index.html">All builds</a>
        <h1>${esc(B.title)}</h1><p class="who">${esc(last.ascendancy)} ${esc(last.class)}</p>
        <p class="summary">${esc(B.summary)}</p>
        <p class="age">${age}${l.late ? " <strong>A game patch came out after that, so some numbers may be out of date.</strong>" : ""}</p>
        ${B.source ? `<p class="age">Based on <a href="${esc(B.source.url)}">${esc(B.source.name)}</a>.</p>` : ""}</div></header>`;
  },
  stages() {
    const groups = [...new Set(B.stages.map(s => s.group))];
    return `<nav class="stages" aria-label="Build stages">${groups.map(g => `<div><span id="g-${slug(g)}">${esc(g)}</span>
      <ul aria-labelledby="g-${slug(g)}">${B.stages.map((s, i) => s.group === g ? `<li><a href="#${slug(s.label)}" data-stage="${i}">${esc(s.label)}</a></li>` : "").join("")}</ul></div>`).join("")}</nav>`;
  },
  show() {
    document.querySelectorAll("[data-stage]").forEach(a => {
      const on = +a.dataset.stage === state.stage;
      on ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current");
      if (on) { const bar = a.closest("nav"), r = a.getBoundingClientRect(); bar.scrollLeft += r.left - (innerWidth - r.width) / 2; }
    });
  },
};
