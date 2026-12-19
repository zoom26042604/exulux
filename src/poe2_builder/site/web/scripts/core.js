// Données, état et outils partagés. Les fichiers de ce dossier sont assemblés dans l'ordre de generate.py.
const B = window.BUILD, T = window.TREE, ASSETS = "../assets";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const fmt = n => Math.round(n).toLocaleString("en-US").replace("-", "−");
const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

const state = { stage: 0, alloc: new Map(), added: new Set(),
  planned: new Set(), nodeActions: null }; // ces deux-là ne servent qu'au compagnon
const stage = () => B.stages[state.stage];
const previous = () => B.stages[state.stage - 1];

const icon = file => `${ASSETS}/icons/${file}`;
const attribute = g => !g ? "none" : g.str && g.str >= g.dex && g.str >= g.int ? "str" : g.dex && g.dex >= g.int ? "dex" : g.int ? "int" : "none";
const gemArt = g => g?.art ? `<img class="gem-art" src="${ASSETS}/items/${esc(g.art)}" alt="" width="78" height="78">`
  : g?.icon ? `<img class="gem-art skill-icon" src="${icon(g.icon)}" alt="" width="64" height="64">` : `<i class="gem-cut ${attribute(g)}" aria-hidden="true"></i>`;

// [[Nom de gemme]] dans les textes du guide -> bouton qui ouvre la gemme
const rich = s => esc(s).replace(/\[\[(.+?)\]\]/g, (_, safe) => {
  const g = B.gems[safe.replace(/&#39;/g, "'")];
  return g ? `<button class="ref" data-gem="${safe}">${gemArt(g)}${safe}</button>` : safe;
});
const bullets = a => `<ul>${a.map(x => `<li>${rich(x)}</li>`).join("")}</ul>`;
const itemName = i => i.rarity === "UNIQUE" ? i.name.split(", ")[0]
  : i.rarity === "RARE" && i.name !== "Imported Item" ? i.name : i.base || i.name; // « Imported Item » : nom absent du .build
const itemKey = i => i && [i.name, i.base, ...i.mods.map(m => m.line)].join("|");
