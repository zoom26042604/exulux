// Shared data, state and tools. The files of this folder are assembled in the order of server.py.
const T = window.TREE, ASSETS = "/assets";
const B = { stage: null, gems: {}, art: null }; // build on display
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const fmt = n => Math.round(n).toLocaleString("en-US").replace("-", "−");

const state = { alloc: new Map(), planned: new Set(), nodeActions: null };
const stage = () => B.stage;

const icon = file => `${ASSETS}/icons/${file}`;
const attribute = g => !g ? "none" : g.str && g.str >= g.dex && g.str >= g.int ? "str" : g.dex && g.dex >= g.int ? "dex" : g.int ? "int" : "none";
const gemArt = g => g?.art ? `<img class="gem-art" src="${ASSETS}/items/${esc(g.art)}" alt="" width="78" height="78">`
  : g?.icon ? `<img class="gem-art skill-icon" src="${icon(g.icon)}" alt="" width="64" height="64">` : `<i class="gem-cut ${attribute(g)}" aria-hidden="true"></i>`;
const itemName = i => i.rarity === "UNIQUE" ? i.name.split(", ")[0]
  : i.rarity === "RARE" && i.name !== "Imported Item" ? i.name // "Imported Item": the .build does not give a name
  : i.rarity === "MAGIC" && i.base && i.name?.includes(i.base) ? i.name : i.base || i.name; // magic: "Hale Twig Circlet of the Cloud"
