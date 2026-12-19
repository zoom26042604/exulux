// Gemmes : une ligne par compétence, la principale en premier.
const skills = {
  html: () => `<section id="skills"><h2>Skill gems</h2><div class="skills" id="skill-list"></div></section>`,

  show() {
    const isMain = ([g]) => g.name === stage().mainSkill;
    $("skill-list").innerHTML = [...stage().skills].sort((a, b) => isMain(b) - isMain(a)).map(group => {
      const [main, ...rest] = group, d = B.gems[main.name];
      return `<article class="skill${isMain(group) ? " lead" : ""}"><div><button class="skill-gem" data-gem="${esc(main.name)}">${gemArt(d)}
        <span><b class="${attribute(d)}">${esc(main.name)}</b><small>Level ${main.level}</small></span></button></div>
        ${rest.length ? `<ul class="supports" aria-label="Linked gems">${rest.map(g => `<li><button data-gem="${esc(g.name)}">${gemArt(B.gems[g.name])}<span>${esc(g.name)}</span></button></li>`).join("")}</ul>` : ""}</article>`;
    }).join("") || "<p>No skill gem yet.</p>";
  },
};
