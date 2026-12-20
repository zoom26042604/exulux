// Passive tree drawn on a canvas, with the game's frames, the numbered steps of the route (plan.js) and a search.
const tree = (() => {
  const RADIUS = { Notable: 62, Keystone: 88, Socket: 62, Normal: 34 };
  const FRAME = { Notable: ["notable", 1.5], Keystone: ["keystone", 1.5], Socket: ["socket", 1.35], Normal: ["normal", 1.45] };
  const ART_SPAN = 1.12; // the artwork goes slightly beyond the ascendancy passives
  let cv, cx, colors, view = { x: 0, y: 0, k: .05 }, ascendancy = false, which = null, exploring = false, hover = null, focus = null, queued = false;
  let steps = [], stepOf = new Map(), lit = new Set(), words = "", found = new Set(), touched = false; // touched: the player moved the tree
  const images = {};
  const image = src => {
    if (!images[src]) { const i = images[src] = new Image(); i.onload = redraw; i.src = src; }
    return images[src].complete && images[src].naturalWidth ? images[src] : null;
  };
  const isStart = n => n[2].endsWith("ClassStart");
  // The ascendancy on display: the one of the character, or else the one of its target, or the one it looks at
  const mine = () => stage().ascendancy ?? which ?? app.me.target?.ascendancy ?? app.me.ascendancies[0]?.[1];
  const visible = (id, n) => ascendancy ? n[5] === mine() : !n[5] && (!n[6] || state.alloc.has(+id));

  // The panel covers the left of the tree: what we show is centred in the rest
  const covered = () => { const p = $("plan"); return p && !p.hidden && getComputedStyle(p).position === "absolute" ? p.offsetWidth : 0; };
  const middle = () => { const c = covered(); return [c + (cv.clientWidth - c) / 2, cv.clientHeight / 2]; };

  const html = () => `<section id="passives"><h2 class="away">Passive tree</h2>
    <div class="tree-view" id="tree-view"><canvas id="tree" tabindex="0" role="img" aria-label="Passive tree. The list of what to take follows."></canvas>
      <p class="tree-find"><small id="t-found" role="status"></small><input type="search" id="t-find" placeholder="Find a passive or a stat" aria-label="Find a passive or a stat" autocomplete="off"></p>
      <div class="tree-tools"><button id="t-plan" aria-controls="plan"></button><button id="t-main" aria-pressed="true">Whole tree</button><button id="t-asc" aria-pressed="false">Ascendancy</button>
        <button id="t-out" aria-label="Zoom out">−</button><button id="t-in" aria-label="Zoom in">+</button><button id="t-fit">Fit</button>
        <button id="t-full" aria-pressed="false">Full screen</button><button id="t-explore" aria-pressed="false">Move with fingers</button></div>
    <p class="tree-which" id="t-which" hidden></p></div>
    <aside class="plan" id="plan" aria-label="What to take"></aside></section>`;

  function show(keepView) {
    full(document.documentElement.classList.contains("tree-full"));
    if (keepView !== true) { touched = false; setAscendancy(false); fit(); } else setAscendancy(ascendancy);
    $("t-find").value = words; search();
  }

  function setAscendancy(on) {
    ascendancy = on;
    $("t-asc").setAttribute("aria-pressed", on); $("t-main").setAttribute("aria-pressed", !on);
    const box = $("t-which"), free = on && !stage().ascendancy;
    box.hidden = !free;
    if (free) box.innerHTML = `<span>Not chosen yet</span>${app.me.ascendancies.map(([, name]) => act("tree-which", esc(name), name, name === mine() ? "link chosen" : "link")).join("")}`;
  }
  const bounds = nodes => {
    const xs = nodes.map(n => n[0]), ys = nodes.map(n => n[1]);
    return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
  };
  const shown = () => Object.entries(T.nodes).filter(([id, n]) => visible(id, n));
  function fit() {
    focus = null;
    const now = steps.some(x => x.now), next = new Set(steps.filter((x, i) => now ? x.now : !i).flatMap(x => x.ids));
    const all = shown(), taken = all.filter(([id]) => ascendancy || state.alloc.has(+id) || next.has(+id));
    if (!all.length) return redraw();
    const b = bounds((taken.length ? taken : all).map(([, n]) => n)), margin = ascendancy ? 500 : 700;
    view = { x: (b.x0 + b.x1) / 2, y: (b.y0 + b.y1) / 2,
      k: Math.min((cv.clientWidth - covered()) / (b.x1 - b.x0 + margin), cv.clientHeight / (b.y1 - b.y0 + margin), .45) };
    redraw();
  }
  // Shows a group of passives, in view
  function over(ids) {
    const nodes = ids.map(i => T.nodes[i]).filter(Boolean);
    if (!nodes.length) return;
    const b = bounds(nodes);
    if (nodes[0][5]) which = nodes[0][5];
    touched = true; setAscendancy(!!nodes[0][5]);
    if (ascendancy) return fit();
    focus = null;
    view = { x: (b.x0 + b.x1) / 2, y: (b.y0 + b.y1) / 2, k: Math.min((cv.clientWidth - covered()) / (b.x1 - b.x0 + 900), cv.clientHeight / (b.y1 - b.y0 + 900), .3) };
    redraw(); $("tree-view").scrollIntoView({ block: "center" });
  }
  // The whole character with the next steps. Leaves the tree alone if the player has already moved it
  const home = force => { if (force) { touched = false; setAscendancy(false); } if (!touched) fit(); };
  function setSteps(list) {
    steps = list; stepOf = new Map(list.flatMap(x => x.ids.map(id => [id, x])));
    state.planned = new Set([...stepOf.keys()].filter(id => !state.alloc.has(id)));
    redraw();
  }
  const light = ids => { const next = new Set(ids ?? []); if (next.size || lit.size) { lit = next; redraw(); } };
  function search() {
    const all = words.toLowerCase().split(/\s+/).filter(Boolean);
    found = new Set(!all.length ? [] : shown().filter(([, n]) => !isStart(n) && all.every(w => `${n[3]} ${n[4].join(" ")}`.toLowerCase().includes(w))).map(([id]) => +id));
    $("t-found").textContent = all.length ? `${found.size} found` : "";
    redraw();
  }
  function full(on) {
    document.documentElement.classList.toggle("tree-full", on);
    $("t-full").setAttribute("aria-pressed", on); $("t-full").textContent = on ? "Leave full screen" : "Full screen";
  }
  function goTo(id) {
    touched = true;
    const n = T.nodes[id];
    if (n[5]) which = n[5];
    setAscendancy(!!n[5]); fit();
    if (!n[5]) view = { x: n[0], y: n[1], k: .2 };
    focus = id; redraw();
    $("tree-view").scrollIntoView({ block: "center" }); // no animation: the details are placed from the final position
    const r = cv.getBoundingClientRect(), [mx, my] = middle();
    details.node(id, r.left + mx + (n[0] - view.x) * view.k + 24, r.top + my + (n[1] - view.y) * view.k, true);
  }

  function drawFrame(n, r, kind) {
    const [file, span] = FRAME[n[2]] ?? FRAME.Normal, frame = image(`${ASSETS}/frames/${file}${kind}.webp`), f = r * span;
    if (frame) cx.drawImage(frame, n[0] - f, n[1] - f, 2 * f, 2 * f);
  }
  function redraw() { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; draw(); }); } }
  function draw() {
    const dpr = devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight, px = 1 / view.k, [mx, my] = middle();
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    cx.setTransform(1, 0, 0, 1, 0, 0); cx.clearRect(0, 0, cv.width, cv.height);
    cx.setTransform(dpr * view.k, 0, 0, dpr * view.k, dpr * (mx - view.x * view.k), dpr * (my - view.y * view.k));
    const picture = ascendancy && app.me.ascendancies.find(([, name]) => name === mine())?.[2];
    if (picture) {
      const art = image(`${ASSETS}/art/${picture}`), nodes = shown().map(([, n]) => n);
      if (art && nodes.length) {
        const b = bounds(nodes), size = Math.max(b.x1 - b.x0, b.y1 - b.y0) * ART_SPAN;
        cx.globalAlpha = .45; cx.drawImage(art, (b.x0 + b.x1 - size) / 2, (b.y0 + b.y1 - size) / 2, size, size); cx.globalAlpha = 1;
      }
    }
    const lines = [[], [], [], [], []], has = id => state.alloc.has(id) || isStart(T.nodes[id]); // idle, later, now, taken, pointed at
    for (const [a, b, shape] of T.edges) {
      if (!visible(a, T.nodes[a]) || !visible(b, T.nodes[b])) continue;
      const one = has(a) ? null : stepOf.get(a), two = has(b) ? null : stepOf.get(b);
      const kind = !(has(a) || one) || !(has(b) || two) ? 0 : !one && !two ? state.alloc.has(a) || state.alloc.has(b) ? 3 : 0
        : lit.has(one ? a : b) && lit.has(two ? b : a) ? 4 : [one, two].some(x => x && !x.now) ? 1 : 2;
      lines[kind].push(shape);
    }
    [[colors.idle, Math.max(9, px)], [colors.later, Math.max(16, 2 * px)], [colors.planned, Math.max(20, 3 * px)], [colors.taken, Math.max(20, 2.5 * px)], [colors.text, Math.max(26, 5 * px)]].forEach(([color, width], i) => {
      cx.strokeStyle = color; cx.lineWidth = width; cx.beginPath();
      for (const s of lines[i]) {
        if (s.length === 4) { cx.moveTo(s[0], s[1]); cx.lineTo(s[2], s[3]); }
        else { cx.moveTo(s[0] + s[2] * Math.cos(s[3]), s[1] + s[2] * Math.sin(s[3])); cx.arc(s[0], s[1], s[2], s[3], s[4]); }
      }
      cx.stroke();
    });
    const halfW = w * px + 150, halfH = h / 2 * px + 150, sheet = image(`${ASSETS}/icons/${T.icons.file}`);
    for (const [id, n] of shown()) {
      if (isStart(n) || Math.abs(n[0] - view.x) > halfW || Math.abs(n[1] - view.y) > halfH) continue;
      const a = state.alloc.get(+id), marked = +id === hover || +id === focus;
      const step = !a && stepOf.get(+id), planned = !!step;
      cx.globalAlpha = found.size && !found.has(+id) ? .3 : 1;
      const r = Math.max(RADIUS[n[2]] ?? 34, a ? (n[2] === "Normal" ? 3 : w < 600 ? 7 : 10) * px : planned ? 4 * px : 1.2 * px);
      cx.beginPath(); cx.arc(n[0], n[1], r, 0, 7);
      cx.fillStyle = planned ? step.now ? colors.planned : colors.later : a ? colors.taken : n[2] === "Normal" ? colors.idle : colors.idleBig; cx.fill();
      if (a && r * view.k > 6) {
        const pic = a.icon && image(icon(a.icon));
        if (pic) { cx.save(); cx.clip(); cx.drawImage(pic, n[0] - r, n[1] - r, 2 * r, 2 * r); cx.restore(); }
        drawFrame(n, r, "");
      } else if (!a && r * view.k > 4) {
        const { columns, size } = T.icons, i = n[7];
        if (sheet && i >= 0) cx.drawImage(sheet, i % columns * size, Math.floor(i / columns) * size, size, size, n[0] - r, n[1] - r, 2 * r, 2 * r);
        drawFrame(n, r, planned ? "-next" : "-off");
      }
      cx.globalAlpha = 1;
      if (marked || found.has(+id)) {
        cx.beginPath(); cx.arc(n[0], n[1], Math.max(r * 1.5, 6 * px), 0, 7);
        cx.lineWidth = (marked ? 3 : 2) * px; cx.strokeStyle = colors.text; cx.stroke();
      }
    }
    // The number of each step, always the same size on screen
    cx.font = `${15 * px}px ${colors.font}`; cx.textAlign = "center"; cx.textBaseline = "middle";
    for (const step of steps) {
      const id = step.ids.at(-1), n = T.nodes[id];
      if (!step.n || !n || !visible(id, n) || state.alloc.has(id)) continue;
      const r = Math.max(RADIUS[n[2]] ?? 34, 4 * px), x = n[0] + r * .8 + 6 * px, y = n[1] - r * .8 - 6 * px, on = lit.has(id);
      cx.beginPath(); cx.arc(x, y, 12 * px, 0, 7); cx.fillStyle = on ? colors.text : step.now ? colors.planned : colors.later; cx.fill();
      cx.fillStyle = on || step.now ? colors.ground : colors.text; cx.fillText(step.n, x, y + px);
    }
  }

  function nearest(mx, my, reach) {
    const [cxm, cym] = middle(), x = (mx - cxm) / view.k + view.x, y = (my - cym) / view.k + view.y;
    let best = null, distance = Math.max(80, reach / view.k) ** 2;
    for (const [id, n] of shown()) {
      const d = (n[0] - x) ** 2 + (n[1] - y) ** 2;
      if (d < distance && !isStart(n)) { distance = d; best = +id; }
    }
    return best;
  }
  function zoom(factor, ...at) {
    const [cxm, cym] = middle(), [mx, my] = at.length ? at : [cxm, cym];
    touched = true;
    const k = Math.max(.01, Math.min(.9, view.k * factor)), dx = mx - cxm, dy = my - cym;
    view.x += dx * (1 / view.k - 1 / k); view.y += dy * (1 / view.k - 1 / k); view.k = k; redraw();
  }
  function explore(on) {
    exploring = on; $("tree-view").classList.toggle("exploring", on);
    $("t-explore").setAttribute("aria-pressed", on); $("t-explore").textContent = on ? "Back to scrolling" : "Move with fingers";
  }

  function start() {
    cv = $("tree"); cx = cv.getContext("2d");
    const css = getComputedStyle(document.documentElement), probe = document.createElement("i");
    document.body.append(probe);
    const read = name => { probe.style.color = css.getPropertyValue(name); return getComputedStyle(probe).color; };
    colors = { idle: read("--tree-idle"), idleBig: read("--tree-idle-big"), taken: read("--gold"), text: read("--text"), planned: read("--up"),
      later: read("--tree-later"), ground: read("--ground-deep"), font: css.getPropertyValue("--display") };
    probe.remove();

    const at = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const fingers = new Map();
    let moved = 0;
    cv.addEventListener("pointerdown", e => {
      fingers.set(e.pointerId, at(e)); moved = 0;
      if (e.pointerType === "mouse" || exploring) cv.setPointerCapture(e.pointerId);
    });
    cv.addEventListener("pointermove", e => {
      const now = at(e), was = fingers.get(e.pointerId);
      if (was && (e.pointerType === "mouse" || exploring)) {
        const other = [...fingers].find(([id]) => id !== e.pointerId)?.[1];
        if (other) zoom(Math.hypot(now[0] - other[0], now[1] - other[1]) / (Math.hypot(was[0] - other[0], was[1] - other[1]) || 1), ...other);
        else { view.x -= (now[0] - was[0]) / view.k; view.y -= (now[1] - was[1]) / view.k; touched = true; redraw(); }
        moved += Math.hypot(now[0] - was[0], now[1] - was[1]);
        fingers.set(e.pointerId, now); if (moved > 4) details.hide(true);
      } else if (e.pointerType === "mouse") {
        const id = nearest(...now, 8);
        if (id !== hover) { hover = id; redraw(); }
        id ? details.node(id, e.clientX, e.clientY) : details.hide();
      }
    });
    const release = e => fingers.delete(e.pointerId);
    cv.addEventListener("pointerup", release); cv.addEventListener("pointercancel", release);
    cv.addEventListener("pointerleave", () => { hover = null; details.hide(); redraw(); });
    cv.addEventListener("click", e => {
      if (moved > 4) return;
      const id = nearest(...at(e), e.pointerType === "touch" ? 20 : 8);
      focus = id; redraw();
      id ? details.node(id, e.clientX, e.clientY, true) : details.hide(true);
    });
    cv.addEventListener("wheel", e => { if (document.activeElement === cv || document.documentElement.scrollHeight <= innerHeight + 1) { e.preventDefault(); zoom(Math.exp(-e.deltaY * .0015), ...at(e)); } }, { passive: false });
    cv.addEventListener("keydown", e => {
      const step = 60 / view.k, move = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
      if (move) { e.preventDefault(); view.x += move[0]; view.y += move[1]; redraw(); }
      if (e.key === "+" || e.key === "=") zoom(1.3);
      if (e.key === "-") zoom(1 / 1.3);
    });
    $("t-main").onclick = () => { setAscendancy(false); fit(); search(); };
    $("t-asc").onclick = () => { setAscendancy(true); fit(); search(); };
    $("t-full").onclick = () => full(!document.documentElement.classList.contains("tree-full"));
    $("t-find").addEventListener("input", e => { words = e.target.value.trim(); search(); });
    $("t-find").addEventListener("keydown", e => { if (e.key === "Enter" && found.size) over([...found]); });
    $("t-in").onclick = () => zoom(1.4); $("t-out").onclick = () => zoom(1 / 1.4); $("t-fit").onclick = fit;
    $("t-explore").onclick = () => explore(!exploring);
    new ResizeObserver(redraw).observe(cv);
  }
  const look = name => { which = name; setAscendancy(true); fit(); search(); };
  return { look, mine, goTo, home, html, light, over, show, start, stepOf: id => stepOf.get(id), steps: setSteps };
})();
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && details.box.hidden && app.view === "passives" && document.documentElement.classList.contains("tree-full")) $("t-full").click();
}, true);
