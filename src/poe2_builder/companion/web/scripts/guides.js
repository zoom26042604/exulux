// Un dossier qui ne contient que des personnages enregistrés n'est pas un guide à suivre
const followable = () => app.over.guides.filter(g => g.stages.some(s => !app.over.saved[`${g.folder}/${s.file}`]));

// « Guides » : le build suivi et l'étape visée.
views.guides = {
  html() {
    const f = app.me.follow, t = app.me.target;
    return `<section><h2>Guides</h2><p class="wide">The companion compares your character with one stage of a guide. On its own, it aims for the first stage above your level.</p>
      <ul class="guides">${followable().map(g => {
        const on = f?.folder === g.folder;
        return `<li><h3 class="${on ? "followed" : ""}">${esc(g.title)}</h3><p>${esc(g.summary)}</p>
          ${on ? `<p><label>Stage to aim for <select data-stage-pick="${esc(g.folder)}">${options([["", `Automatic${f.stage ? "" : `, now ${t.label}`}`], ...g.stages.map(s => [s.file, s.label])], f.stage ?? "")}</select></label></p>` : ""}
          <p class="row">${on ? act("guide", "Stop following", null, "link") : act("guide", "Follow this guide", { folder: g.folder })}
            ${g.page ? `<a class="link" href="${esc(g.page)}">Read the guide</a>` : ""}
            ${on ? `<a class="link" href="/app/files/target.build?guide=${encodeURIComponent(g.folder)}&amp;stage=${encodeURIComponent(t.file)}">Download ${esc(t.label)} for the game</a>` : ""}</p></li>`;
      }).join("")}</ul></section>`;
  },
};
actions.guide = guide => change("update", { guide }, guide ? "Guide followed" : "No guide followed");
document.addEventListener("change", e => {
  const folder = e.target.dataset.stagePick;
  if (folder) change("update", { guide: { folder, stage: e.target.value || null } }, "Target changed");
});
