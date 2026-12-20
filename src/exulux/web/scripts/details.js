// Details of an item, gem or passive. The mouse opens them on hover; a click, a tap or Enter pins them.
const details = (() => {
  const box = document.createElement("aside");
  box.id = "details"; box.hidden = true; box.setAttribute("aria-live", "polite");
  let pinned = null;
  const lines = a => a.length ? `<ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";

  const card = html => `<div class="text-card">${html}</div>`;
  const gem = name => {
    const g = B.gems[name];
    return card(g ? `<h3 class="${attribute(g)}">${esc(g.name)}</h3><p class="sub">${esc(g.tags)}</p><p>${esc(g.text)}</p>`
      : `<h3>${esc(name)}</h3><p>Path of Building has no description for this gem.</p>`);
  };
  const node = id => {
    const a = state.alloc.get(id), n = T.nodes[id];
    const when = a ? "Taken" : app.view === "passives" && tree.stepOf(id) ? tree.stepOf(id).n ? `Step ${tree.stepOf(id).n} of the list` : "In the build, from an earlier act" : state.planned.has(id) ? "Suggested next" : "Not taken";
    return card(`<h3>${esc(a?.name ?? n[3])}</h3><p class="sub">${esc(when)}</p>${lines(a?.stats ?? n[4])}${n[2] === "Socket" && app.view === "passives" && plan.act ? goal.jewel(id, plan.act, true) : ""}${state.nodeActions?.(id) ?? ""}`);
  };
  const content = el => el.dataset.unique ? finder.card(el.dataset.unique) : el.dataset.base ? finder.baseCard(el.dataset.base) : el.dataset.gem ? gem(el.dataset.gem) : el.dataset.slot ? equipment.card(el.dataset.slot) : node(+el.dataset.node);

  function place(html, x, y) {
    if (!html) return hide(true);
    box.innerHTML = `${html}<button class="close" data-close>Close</button>`;
    box.hidden = false;
    box.classList.toggle("pinned", !!pinned);
    const r = box.getBoundingClientRect(), gap = 16;
    box.style.setProperty("--x", `${Math.max(8, Math.min(x + gap, innerWidth - r.width - 8))}px`);
    box.style.setProperty("--y", `${Math.max(8, y + gap + r.height > innerHeight ? y - r.height - gap : y + gap)}px`);
  }
  function hide(force) {
    if (pinned && !force) return;
    pinned?.removeAttribute?.("aria-expanded");
    pinned = null; box.hidden = true;
  }
  function pin(el, html, x, y) { hide(true); pinned = el; el.setAttribute?.("aria-expanded", "true"); place(html, x, y); }

  const SOURCE = "[data-gem],[data-slot],[data-node],[data-unique],[data-base]";
  // On a large screen, the item shows next to the inventory (equipment.js), not in a tooltip
  const source = e => { const el = e.target.closest?.(SOURCE); return el?.dataset.slot && equipment.hasPanel() ? null : el; };
  document.addEventListener("pointerover", e => {
    const el = source(e);
    if (el && !pinned && e.pointerType === "mouse") place(content(el), e.clientX, e.clientY);
  });
  document.addEventListener("pointerout", e => { if (e.pointerType === "mouse" && e.target.closest?.(SOURCE)) hide(); });
  document.addEventListener("click", e => {
    if (e.target.closest("[data-close]")) { const back = pinned; hide(true); back?.focus?.(); return; }
    if (box.contains(e.target) || e.target.id === "tree") return;
    const el = source(e);
    if (!el || el === pinned || el.dataset.hover !== undefined) return hide(true); // `data-hover`: a click does something else
    const r = el.getBoundingClientRect();
    pin(el, content(el), e.clientX || r.left, e.clientY || r.bottom);
  });
  document.addEventListener("keydown", e => { if (e.key === "Escape") { const back = pinned; hide(true); back?.focus?.(); } });
  return { box, hide, node: (id, x, y, keep) => keep ? pin({ id }, node(id), x, y) : !pinned && place(node(id), x, y) };
})();
