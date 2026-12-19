// Gemmes : une ligne par compétence, la principale en premier.
const skills = {
  html: () => `<section id="skills"><h2>Skill gems</h2><div class="skills" id="skill-list"></div></section>`,

  show() {
    const p = previous(), before = new Set((p?.skills ?? []).flat().map(g => g.name));
    const fresh = g => p && !before.has(g.name) ? "<small class=\"up\">new</small>" : "";
    const isMain = ([g]) => g.name === stage().mainSkill;
    const ordered = [...stage().skills].sort((a, b) => isMain(b) - isMain(a));
    $("skill-list").innerHTML = ordered.map(group => {
      const [main, ...rest] = group, d = B.gems[main.name];
      return `<article class="skill${isMain(group) ? " lead" : ""}"><div><button class="skill-gem" data-gem="${esc(main.name)}">${gemArt(d)}
        <span><b class="${attribute(d)}">${esc(main.name)}</b><small>Level ${main.level}</small>${fresh(main)}</span></button>
        ${B.gemRoles?.[main.name] ? `<p>${rich(B.gemRoles[main.name])}</p>` : ""}</div>
        ${rest.length ? `<ul class="supports" aria-label="Linked gems">${rest.map(g => `<li><button data-gem="${esc(g.name)}">${gemArt(B.gems[g.name])}<span>${esc(g.name)}</span>${fresh(g)}</button></li>`).join("")}</ul>` : ""}</article>`;
    }).join("");
  },
};
