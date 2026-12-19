(() => {
  const B = window.BUILD, T = window.TREE;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const fmt = n => Math.round(n).toLocaleString("en-US");
  const icon = f => f ? `../assets/icons/${f}` : null;
  let current = 0;

  // --- textes -------------------------------------------------------------
  const attr = g => !g ? "" : g.str >= g.dex && g.str >= g.int && g.str ? "str" : g.dex >= g.int && g.dex ? "dex" : g.int ? "int" : "";
  const rich = s => esc(s).replace(/\[\[(.+?)\]\]/g, (_, n) => {
    const name = n.replace(/&#39;/g, "'"), g = B.gems[name];
    return g ? `<button class="ref ${attr(g)}" data-gem="${n}">${g.icon ? `<img src="${icon(g.icon)}" alt="">` : ""}${n}</button>` : n;
  });
  const list = a => `<ul class="plain">${a.map(x => `<li>${rich(x)}</li>`).join("")}</ul>`;
  const gemHtml = (g, isNew, sub) => {
    const d = B.gems[g.name];
    return `<button class="gem" data-gem="${esc(g.name)}">${d?.icon ? `<img src="${icon(d.icon)}" alt="">` : `<i class="${attr(d)}"></i>`}
      <span class="${attr(d)}">${esc(g.name)}${sub ? `<small>${sub}</small>` : ""}${isNew ? `<small class="new-mark">new</small>` : ""}</span></button>`;
  };

  // --- sections -----------------------------------------------------------
  const STATS = [["CombinedDPS", "Damage per second"], ["TotalEHP", "Effective hit pool"], ["Life", "Life"], ["EnergyShield", "Energy Shield"],
    ["Mana", "Mana"], ["Spirit", "Spirit"], ["FireResist", "Fire resistance", "%"], ["ColdResist", "Cold resistance", "%"],
    ["LightningResist", "Lightning resistance", "%"], ["ChaosResist", "Chaos resistance", "%"], ["CritChance", "Critical hit chance", "%"], ["Armour", "Armour"]];
  const SLOTS = [["w1", "Weapon 1", "weapon"], ["w2", "Weapon 2", "shield"], ["he", "Helmet", "helmet"], ["bo", "Body Armour", "body_armour"],
    ["gl", "Gloves", "gloves"], ["ft", "Boots", "boots"], ["am", "Amulet", "amulet"], ["be", "Belt", "belt"], ["r1", "Ring 1", "ring_left"],
    ["r2", "Ring 2", "ring_right"], ["f1", "Flask 1", "flask"], ["f2", "Flask 2", "flask"], ["c1", "Charm 1"], ["c2", "Charm 2"], ["c3", "Charm 3"]];
  const itemKey = i => i && [i.name, i.base, ...i.mods].join("|");

  const missingItem = s => s.items.find(i => i.missing)?.name;
  const numbers = (s, p) => STATS.filter(([k]) => s.stats[k] !== undefined).map(([k, label, unit = ""]) => {
    const gap = k === "CombinedDPS" && missingItem(s);
    if (gap) return `<div><dt>${label}</dt><dd>${fmt(s.stats[k])}</dd><small class="down">without ${esc(gap)}</small></div>`;
    const v = s.stats[k], d = p && !(k === "CombinedDPS" && missingItem(p)) && p.stats[k] !== undefined ? Math.round(v) - Math.round(p.stats[k]) : 0;
    const change = d ? `<small class="${d > 0 ? "up" : "down"}">${d > 0 ? "+" : "−"}${fmt(Math.abs(d))}${unit} since ${esc(p.label)}</small>` : "";
    return `<div><dt>${label}</dt><dd>${fmt(v)}${unit}</dd>${change}</div>`;
  }).join("");

  const slotHtml = (s, p, [area, name, img]) => {
    const it = s.items.find(i => i.slot === name), old = p?.items.find(i => i.slot === name);
    const pic = img ? `<img src="../assets/${img}.png" alt="">` : "";
    const style = area ? ` style="grid-area:${area}"` : "";
    if (!it) return `<div class="slot empty"${style}>${esc(name)}</div>`;
    const label = it.rarity === "UNIQUE" ? it.name.split(", ")[0] : it.base || it.name;
    return `<button class="slot ${it.rarity}${p && itemKey(it) !== itemKey(old) ? " changed" : ""}"${style} data-slot="${esc(name)}">${pic}<span>${esc(label)}</span></button>`;
  };

  const skills = (s, p) => {
    const before = new Set((p?.skills ?? []).flat().map(g => g.name));
    return s.skills.map(([main, ...rest]) => `<div class="skill"><div class="main-gem">${gemHtml(main, p && !before.has(main.name), `Level ${main.level}`)}</div>
      <p>${esc(B.gemRoles?.[main.name] ?? "")}</p><div class="supports">${rest.map(g => gemHtml(g, p && !before.has(g.name))).join("")}</div></div>`).join("");
  };

  const isBig = n => ["Notable", "Keystone"].includes(T.nodes[n.id]?.[2]);
  const notables = s => s.nodes.filter(isBig).sort((a, b) => a.name.localeCompare(b.name)).map(n =>
    `<li><button data-node="${n.id}">${n.icon ? `<img src="${icon(n.icon)}" alt="">` : ""}<span>${esc(n.name)}${added.has(n.id) ? ` <span class="up">new</span>` : ""}</span></button></li>`).join("");

  let added = new Set(), alloc = new Map();
  const $ = id => document.getElementById(id);

  document.getElementById("app").innerHTML = `
    <header class="top"><canvas id="tree" tabindex="0" aria-label="Passive tree. Drag to move, scroll to zoom."></canvas>
      <div class="intro"><a class="back" href="../index.html">All builds</a><div><h1>${esc(B.title)}</h1><p class="quiet" id="who"></p></div>
        <p class="stage-text" id="stage-text"></p>
        <div class="tree-info"><p id="points"></p>${B.source ? `<p class="quiet">Based on <a href="${esc(B.source.url)}">${esc(B.source.name)}</a></p>` : ""}</div></div>
      <div class="tree-tools"><button id="asc" aria-pressed="false">Ascendancy</button><button id="fit">Fit to build</button></div></header>
    <nav class="stages"><div role="tablist">${B.stages.map((s, i) => `<button role="tab" data-stage="${i}">${esc(s.label)}</button>`).join("")}</div></nav>
    <main>
      <section><h2 id="numbers-title"></h2><dl class="numbers" id="numbers"></dl><ul class="notes" id="notes"></ul></section>
      <section class="split"><div><h2>How the build works</h2><div class="prose">${B.overview.map(x => `<p>${rich(x)}</p>`).join("")}</div></div>
        <div class="pros"><div><h3 class="good">Strengths</h3>${list(B.strengths)}</div><div><h3 class="bad">Weaknesses</h3>${list(B.weaknesses)}</div></div></section>
      <section class="split"><div><h2>Equipment</h2><div class="gear" id="gear"></div><div class="swap" id="swap"></div>
          <p class="quiet gear-note">Hover or select an item to see its modifiers. A green top edge marks what changed since the previous stage.</p></div>
        <div class="side">${Object.entries(B.gearPriorities ?? {}).map(([k, v]) => `<div><h3>${esc(k)}, most important first</h3>${list(v)}</div>`).join("")}
          ${B.vendorSearch ? `<div><h3>Vendor search</h3><code>${esc(B.vendorSearch)}</code><button class="copy" id="copy">Copy search</button></div>` : ""}</div></section>
      <section><h2>Skill gems</h2><div id="skills"></div></section>
      <section><h2>Key passives</h2><ul class="notables" id="notables"></ul></section>
      <section><h2>How to play it</h2><ol class="rotation">${B.rotation.map(x => `<li><span>${rich(x)}</span></li>`).join("")}</ol></section>
      ${B.quests?.length ? `<section><h2>Quest rewards to pick</h2><table>${B.quests.map(q => `<tr><td>${esc(q.act)}</td><td>${esc(q.place)}</td><td>${esc(q.reward)}</td></tr>`).join("")}</table></section>` : ""}
    </main><div id="tip" role="tooltip"></div>`;

  function show(i) {
    current = i;
    const s = B.stages[i], p = B.stages[i - 1];
    alloc = new Map(s.nodes.map(n => [n.id, n]));
    const old = new Set(p?.nodes.map(n => n.id));
    added = new Set(p ? s.nodes.filter(n => !old.has(n.id)).map(n => n.id) : []);
    document.querySelectorAll("[data-stage]").forEach((b, j) => { b.setAttribute("aria-selected", j === i); b.classList.toggle("past", j < i); });
    $("who").textContent = `${s.ascendancy} ${s.class}, level ${s.level}`;
    $("stage-text").textContent = s.text;
    const removed = p ? p.nodes.filter(n => !alloc.has(n.id)).length : 0;
    $("points").textContent = `${s.nodes.length} passives` + (p ? `, ${added.size} new and ${removed} refunded since ${p.label}` : "");
    $("numbers-title").textContent = `${s.label} at level ${s.level}` + (s.mainSkill ? `, using ${s.mainSkill}` : "");
    $("numbers").innerHTML = numbers(s, p);
    $("notes").innerHTML = s.notes.map(n => `<li>${esc(n)}</li>`).join("");
    $("notes").hidden = !s.notes.length;
    $("gear").innerHTML = SLOTS.map(x => slotHtml(s, p, x)).join("");
    const swap = [[null, "Weapon 1 Swap", "weapon_swap"], [null, "Weapon 2 Swap", "shield_swap"]].filter(x => s.items.some(it => it.slot === x[1]));
    $("swap").innerHTML = swap.length ? `<h3>Second weapon set</h3>${swap.map(x => slotHtml(s, p, x)).join("")}` : "";
    $("skills").innerHTML = skills(s, p);
    $("notables").innerHTML = notables(s);
    history.replaceState(null, "", `#${i + 1}`);
    tip.style.display = "none";
    fit();
  }

  // --- infobulles -----------------------------------------------------------
  const tip = $("tip");
  const lines = a => a.map(x => `<li>${esc(x)}</li>`).join("");
  function tipHtml(el) {
    if (el.dataset.gem) {
      const g = B.gems[el.dataset.gem];
      return g && `<strong class="${attr(g)}">${esc(g.name)}</strong><span class="quiet">${esc(g.tags)}</span><p>${esc(g.text)}</p>`;
    }
    if (el.dataset.slot) {
      const it = B.stages[current].items.find(i => i.slot === el.dataset.slot);
      return `<strong class="${it.rarity}">${esc(it.rarity === "UNIQUE" ? it.name.split(", ")[0] : it.base)}</strong>
        <span class="quiet">${esc(it.rarity === "UNIQUE" ? it.base : "")}${it.level ? ` Requires level ${it.level}` : ""}</span>
        ${it.missing ? "<p>Not in Path of Building yet, so its modifiers are unknown here.</p>" : ""}
        ${it.implicits.length ? `<ul class="implicit">${lines(it.implicits)}</ul>` : ""}<ul>${lines(it.mods)}</ul>`;
    }
    if (el.dataset.node) return nodeTip(+el.dataset.node);
  }
  const nodeTip = id => {
    const a = alloc.get(id), n = T.nodes[id];
    return `<strong>${esc(a?.name ?? n[3])}</strong><span class="quiet">${a ? (added.has(id) ? "Taken at this stage" : "Taken") : "Not taken"}</span><ul>${lines(a?.stats ?? n[4])}</ul>`;
  };
  function place(html, x, y) {
    if (!html) return;
    tip.innerHTML = html; tip.style.display = "block";
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(x + 16, innerWidth - r.width - 8)) + "px";
    tip.style.top = Math.max(8, y + 16 + r.height > innerHeight ? y - r.height - 12 : y + 16) + "px";
  }
  const target = e => e.target.closest?.("[data-gem],[data-slot],[data-node]");
  document.addEventListener("pointerover", e => { const el = target(e); if (el) place(tipHtml(el), e.clientX, e.clientY); });
  document.addEventListener("focusin", e => { const el = target(e); if (el) { const r = el.getBoundingClientRect(); place(tipHtml(el), r.left, r.bottom - 10); } });
  document.addEventListener("pointerout", e => { if (target(e)) tip.style.display = "none"; });
  document.addEventListener("focusout", () => tip.style.display = "none");
  document.addEventListener("click", e => {
    const stage = e.target.closest("[data-stage]"), node = e.target.closest("[data-node]");
    if (stage) show(+stage.dataset.stage);
    if (node) { const n = T.nodes[node.dataset.node]; setAsc(!!n[5]); view = { x: n[0], y: n[1], k: n[5] ? view.k : .22 }; focus = +node.dataset.node; draw(); scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); }
  });
  $("copy")?.addEventListener("click", async e => {
    await navigator.clipboard.writeText(B.vendorSearch).then(() => e.target.textContent = "Copied", () => e.target.textContent = "Select the text and copy it");
  });

  // --- arbre ------------------------------------------------------------------
  const cv = $("tree"), cx = cv.getContext("2d");
  let view = { x: 0, y: 0, k: .05 }, ascOnly = false, hover = null, focus = null;
  const RADIUS = { Notable: 62, Keystone: 85, Socket: 60, Normal: 38 };
  const pics = {};
  const pic = f => { if (!pics[f]) { const i = pics[f] = new Image(); i.onload = () => requestAnimationFrame(draw); i.src = icon(f); } return pics[f]; };
  const visible = (id, n) => ascOnly ? n[5] === B.stages[current].ascendancy : !n[5] && (!n[6] || alloc.has(+id));
  const left = () => innerWidth > 860 ? 380 : 0;

  function setAsc(v) { ascOnly = v; $("asc").setAttribute("aria-pressed", v); }
  function fit() {
    focus = null;
    let pts = Object.entries(T.nodes).filter(([id, n]) => visible(id, n) && (ascOnly || alloc.has(+id))).map(([, n]) => n);
    if (!pts.length) pts = Object.values(T.nodes).filter(n => !n[5]);
    const xs = pts.map(n => n[0]), ys = pts.map(n => n[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const w = cv.clientWidth - left(), h = cv.clientHeight;
    const k = Math.min(w / (x1 - x0 + 900), h / (y1 - y0 + 900), .35);
    view = { x: (x0 + x1) / 2, y: (y0 + y1) / 2, k };
    draw();
  }
  const ox = () => (cv.clientWidth + left()) / 2, oy = () => cv.clientHeight / 2;

  function draw() {
    const dpr = devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    cx.setTransform(1, 0, 0, 1, 0, 0); cx.clearRect(0, 0, cv.width, cv.height);
    cx.setTransform(dpr * view.k, 0, 0, dpr * view.k, dpr * (ox() - view.x * view.k), dpr * (oy() - view.y * view.k));
    const px = 1 / view.k;
    const path = s => { cx.beginPath(); if (s.length === 4) { cx.moveTo(s[0], s[1]); cx.lineTo(s[2], s[3]); } else cx.arc(s[0], s[1], s[2], s[3], s[4]); cx.stroke(); };
    const passes = [[], [], []];
    for (const e of T.edges) {
      if (!visible(e[0], T.nodes[e[0]]) || !visible(e[1], T.nodes[e[1]])) continue;
      const on = alloc.has(e[0]) && alloc.has(e[1]);
      passes[!on ? 0 : added.has(e[0]) || added.has(e[1]) ? 2 : 1].push(e[2]);
    }
    [["#3a4a4f", Math.max(10, px)], ["#7d9c66", Math.max(22, 2.5 * px)], ["#d5f2b4", Math.max(22, 2.5 * px)]].forEach(([c, lw], i) => { cx.strokeStyle = c; cx.lineWidth = lw; passes[i].forEach(path); });
    for (const [id, n] of Object.entries(T.nodes)) {
      if (!visible(id, n) || n[2] === "ClassStart" || n[2] === "AscendClassStart") continue;
      const a = alloc.get(+id), r = Math.max(RADIUS[n[2]] ?? 38, a ? (n[2] === "Normal" ? 3.2 : 9) * px : 1.2 * px);
      cx.beginPath(); cx.arc(n[0], n[1], r, 0, 7);
      cx.fillStyle = a ? "#7d9c66" : n[2] === "Normal" ? "#3a4a4f" : "#4d6067"; cx.fill();
      if (a?.icon && r * view.k > 5) {
        const im = pic(a.icon);
        if (im.complete && im.naturalWidth) { cx.save(); cx.clip(); cx.drawImage(im, n[0] - r, n[1] - r, 2 * r, 2 * r); cx.restore(); }
      }
      if (a || +id === hover || +id === focus) {
        cx.lineWidth = Math.max(8, 1.5 * px); cx.strokeStyle = +id === hover || +id === focus ? "#ffffff" : added.has(+id) ? "#d5f2b4" : "#7d9c66"; cx.stroke();
      }
    }
  }
  const nearest = (mx, my) => {
    const x = (mx - ox()) / view.k + view.x, y = (my - oy()) / view.k + view.y;
    let best = null, bd = Math.max(95, 9 / view.k) ** 2;
    for (const [id, n] of Object.entries(T.nodes)) {
      if (!visible(id, n) || n[2].endsWith("ClassStart")) continue;
      const d = (n[0] - x) ** 2 + (n[1] - y) ** 2;
      if (d < bd) { bd = d; best = +id; }
    }
    return best;
  };
  let drag = null;
  cv.addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); cv.classList.add("drag"); });
  cv.addEventListener("pointerup", () => { drag = null; cv.classList.remove("drag"); });
  cv.addEventListener("pointercancel", () => { drag = null; cv.classList.remove("drag"); });
  cv.addEventListener("pointermove", e => {
    if (drag) { view.x -= (e.clientX - drag[0]) / view.k; view.y -= (e.clientY - drag[1]) / view.k; drag = [e.clientX, e.clientY]; tip.style.display = "none"; draw(); return; }
    const r = cv.getBoundingClientRect(), id = nearest(e.clientX - r.left, e.clientY - r.top);
    if (id !== hover) { hover = id; draw(); }
    id ? place(nodeTip(id), e.clientX, e.clientY) : tip.style.display = "none";
  });
  cv.addEventListener("pointerleave", () => { hover = null; tip.style.display = "none"; draw(); });
  const zoom = (f, mx = ox(), my = oy()) => {
    const k = Math.max(.012, Math.min(.8, view.k * f));
    view.x += (mx - ox()) * (1 / view.k - 1 / k); view.y += (my - oy()) * (1 / view.k - 1 / k); view.k = k; draw();
  };
  cv.addEventListener("wheel", e => { e.preventDefault(); const r = cv.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * .0015), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  cv.addEventListener("keydown", e => {
    const s = 60 / view.k, m = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key];
    if (m) { e.preventDefault(); view.x += m[0]; view.y += m[1]; draw(); }
    if (e.key === "+" || e.key === "=") zoom(1.3);
    if (e.key === "-") zoom(1 / 1.3);
  });
  $("fit").onclick = fit;
  $("asc").onclick = () => { setAsc(!ascOnly); fit(); };
  addEventListener("resize", () => requestAnimationFrame(draw));

  const asked = parseInt(location.hash.slice(1), 10);
  show(asked >= 1 && asked <= B.stages.length ? asked - 1 : 0);
})();
