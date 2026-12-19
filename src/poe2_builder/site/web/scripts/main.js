// Assemblage de la page et navigation. L'étape est dans l'adresse (#endgame) : elle se partage et résiste au rechargement.
$("app").innerHTML = `<a class="skip" href="#equipment">Skip to the build</a>${header.html()}${header.stages()}
  <main>${equipment.html()}${guide.overview()}${skills.html()}${tree.html()}${guide.play()}${guide.quests()}</main>`;
document.body.append(details.box);

function show(i) {
  state.stage = i;
  const old = new Set(previous()?.nodes.map(n => n.id));
  state.alloc = new Map(stage().nodes.map(n => [n.id, n]));
  state.added = new Set(previous() ? stage().nodes.filter(n => !old.has(n.id)).map(n => n.id) : []);
  details.hide(true);
  for (const part of [header, numbers, equipment, skills, tree]) part.show();
}
const asked = () => B.stages.findIndex(s => slug(s.label) === decodeURIComponent(location.hash.slice(1)));
addEventListener("hashchange", () => { const i = asked(); if (i >= 0 && i !== state.stage) show(i); });
document.querySelector(".skip").addEventListener("click", e => { e.preventDefault(); $("equipment").tabIndex = -1; $("equipment").focus(); });
equipment.start();
tree.start();
show(Math.max(0, asked()));
