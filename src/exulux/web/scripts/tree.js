// The passive tree, drawn on one canvas that every page shares. The way of the build grows from the start of the class,
// and the camera flies to what the page talks about. The page around it is in plan.js.
const tree = (() => {
  const N = T.nodes, C = T.centre, cv = document.createElement("canvas"), cx = cv.getContext("2d");
  cv.id = "world"; cv.setAttribute("role", "img"); cv.setAttribute("aria-label", "Passive tree. The list beside it says the same in words.");
  // Half widths, in the units of the tree, as in the game
  const ART = 1500, RING = 2000, GROUP = 380, GIFT = 88, RADIUS = { Notable: 54, Keystone: 88, Socket: 62, Normal: 34 }, SPAN = { Notable: 1.5, Keystone: 1.5, Socket: 1.35, Normal: 1.45 };
  const CLOSEST = .7, FARTHEST = .012, CLOSE = .13; // zoom. CLOSE: the passives the build does not take show their picture
  const isStart = n => n[2].endsWith("ClassStart"), big = n => ["Notable", "Keystone", "Socket"].includes(n[2]);

  // Ascendancies sit far outside the tree in the data: each one is brought to the centre, where the class is
  const members = Map.groupBy(Object.values(N).filter(n => n[5]), n => n[5]), fits = new Map();
  for (const [name, nodes] of members) {
    if (C.discs[name]) { fits.set(name, [C.discs[name][0], C.discs[name][1], 1]); continue; }
    const mean = k => (Math.min(...nodes.map(n => n[k])) + Math.max(...nodes.map(n => n[k]))) / 2, x = mean(0), y = mean(1);
    fits.set(name, [x, y, 1130 / Math.max(1, ...nodes.map(n => Math.hypot(n[0] - x, n[1] - y)))]);
  }
  for (const [a, , s] of T.edges) {
    const fit = fits.get(N[a][5]);
    if (!fit) continue;
    const [x, y, k] = fit;
    s[0] = (s[0] - x) * k; s[1] = (s[1] - y) * k;
    if (s.length === 4) { s[2] = (s[2] - x) * k; s[3] = (s[3] - y) * k; } else s[2] *= k;
  }
  for (const [name, nodes] of members) { const [x, y, k] = fits.get(name); for (const n of nodes) { n[0] = (n[0] - x) * k; n[1] = (n[1] - y) * k; } }

  const linked = new Set(T.edges.flatMap(([a, b]) => [a, b])), links = new Map();
  for (const [a, b] of T.edges) for (const [x, y] of [[a, b], [b, a]]) (links.get(x) ?? links.set(x, []).get(x)).push(y);
  // The art behind a group lights up with one of the notables around it
  const notables = Object.keys(N).filter(i => N[i][2] === "Notable" && !N[i][5]);
  const groups = C.clusters.map(([x, y, art]) => ({ x, y, art, by: notables.filter(i => Math.hypot(N[i][0] - x, N[i][1] - y) < 420).map(Number) }));

  const images = new Map();
  const image = src => {
    if (!images.has(src)) { const i = new Image(); images.set(src, i); i.onload = redraw; i.src = src; }
    const i = images.get(src);
    return i.complete && i.naturalWidth ? i : null;
  };
  const centre = name => image(`/centre/${name}`);

  // What is on display. Sets of passives by act, then the complete build; `owned`: what the character has, null for a build read on its own
  let sets = [[]], owned = null, shownAct = 0, ascendancy = null, quote = null, all = new Set(), pictures = new Map();
  let idle, ground, dots, way = [], depth = new Map(), first = null, turn = null, lit = new Map();
  let found = new Set(), trail = new Set(), numbers = new Map(), gifts = new Map(), jewels = new Map(), mark = null, follow = null;
  let view = { x: 0, y: 0, k: .06 }, flight = null, growth = 0, queued = false;
  const pads = { left: 0, right: 0, bottom: 0 };

  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const redraw = () => { if (!queued) { queued = true; requestAnimationFrame(frame); } };
  // What only an anoint or a quest gives has no line: hidden, unless the build takes it
  const seen = i => { const n = N[i]; return n[5] ? n[5] === ascendancy : all.has(+i) || !n[6] && !C.rewards[i] && (linked.has(+i) || isStart(n)); };

  function trace(path, s, part = 1, back = false) {
    if (s.length === 4) {
      const [x, y, X, Y] = back ? [s[2], s[3], s[0], s[1]] : s;
      path.moveTo(x, y); path.lineTo(x + (X - x) * part, y + (Y - y) * part);
    } else { // always clockwise in the data
      const sweep = ((s[4] - s[3]) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI), from = back ? s[3] + sweep : s[3];
      path.moveTo(s[0] + s[2] * Math.cos(from), s[1] + s[2] * Math.sin(from)); path.arc(s[0], s[1], s[2], from, from + (back ? -sweep : sweep) * part, back);
    }
  }

  // Another build, or a change in it. `act`: its place in `sets`
  function load(next) {
    ({ sets, owned, ascendancy } = next); pictures = next.pictures ?? new Map(); shownAct = next.act;
    all = new Set([...sets.flat(), ...owned ?? []]);
    idle = new Path2D(); ground = new Path2D(); dots = new Path2D(); way = []; depth = new Map();
    for (const [a, b, s] of T.edges) {
      if (!seen(a) || !seen(b)) continue;
      trace(N[a][5] ? ground : idle, s);
      if ((all.has(a) || isStart(N[a])) && (all.has(b) || isStart(N[b]))) way.push([a, b, s]);
    }
    for (const i in N) if (seen(i) && !isStart(N[i])) { const n = N[i], r = (RADIUS[n[2]] ?? 34) * .55; dots.moveTo(n[0] + r, n[1]); dots.arc(n[0], n[1], r, 0, 7); }
    first = Object.keys(N).find(i => N[i][5] === ascendancy && isStart(N[i])) ?? null;
    // How far each passive is from the start: the way is drawn in that order
    const main = [...all].filter(i => N[i] && !N[i][5] && !C.rewards[i]).sort((a, b) => Math.hypot(N[a][0], N[a][1]) - Math.hypot(N[b][0], N[b][1]));
    for (const start of [...main, ...first ? [+first] : [], ...all]) {
      if (depth.has(start)) continue;
      const queue = [[start, 0]];
      while (queue.length) {
        const [i, d] = queue.shift();
        if (depth.has(i)) continue;
        depth.set(i, d);
        for (const j of links.get(i) ?? []) if (all.has(j)) queue.push([j, d + 1]);
      }
    }
    // The lit part of the ring points to the start of the class
    const near = N[main[0]], start = near && Object.values(N).filter(n => n[2] === "ClassStart").sort((a, b) => Math.hypot(a[0] - near[0], a[1] - near[1]) - Math.hypot(b[0] - near[0], b[1] - near[1]))[0];
    turn = start ? Math.atan2(start[1], start[0]) + Math.PI / 2 : null;
    lit = new Map([...taken(shownAct)].map(i => [i, 0])); if (first) lit.set(+first, 0);
    if (quote?.of !== ascendancy) {
      const name = ascendancy; quote = { of: name };
      if (name) request(`quote?ascendancy=${encodeURIComponent(name)}`).then(r => { if (quote.of === name && r.quote) { quote = { of: name, ...r.quote }; redraw(); } }).catch(() => {}); // the tree stays useful without it
    }
    redraw();
  }
  const taken = at => new Set([...sets[at] ?? [], ...owned ?? []].filter(i => N[i]));

  // The passives of another act grow from those already there
  function setAct(to) {
    const had = taken(shownAct), has = taken(to), fresh = [...has].filter(i => !had.has(i)), order = [...new Set(fresh.map(i => depth.get(i)))].sort((a, b) => a - b);
    const wait = Math.min(70, 850 / Math.max(1, order.length)), start = still() ? 0 : performance.now() + 160;
    lit = new Map([...has].map(i => [i, had.has(i) || !start ? 0 : start + order.indexOf(depth.get(i)) * wait]));
    if (first) lit.set(+first, 0);
    growth = start + order.length * wait + 300; shownAct = to; redraw();
  }

  // --- Camera ---
  const room = () => [Math.max(120, cv.clientWidth - pads.left - pads.right), Math.max(120, cv.clientHeight - pads.bottom)];
  const middle = () => { const [w, h] = room(); return [pads.left + w / 2, h / 2]; };
  function fly(to) { if (still()) { view = to; flight = null; } else flight = { from: { ...view }, to, at: performance.now() }; redraw(); }
  function show(ids, margin = 1500, most = .17) {
    const nodes = ids.map(i => N[i]).filter(Boolean), [w, h] = room();
    if (!nodes.length) return fly({ x: 0, y: 0, k: Math.min(w, h) / 4600 });
    if (nodes.length > 1 && nodes.every(n => n[5])) return fly({ x: 0, y: 0, k: Math.min(w, h) / 3500 }); // the whole disc of the ascendancy, with its ring
    const xs = nodes.map(n => n[0]), ys = nodes.map(n => n[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    fly({ x: (x0 + x1) / 2, y: (y0 + y1) / 2, k: Math.min(w / (x1 - x0 + margin), h / (y1 - y0 + margin), most) });
  }
  function zoom(by, X, Y) {
    const [mx, my] = middle(); X ??= mx; Y ??= my; flight = null;
    const k = Math.max(FARTHEST, Math.min(CLOSEST, view.k * by)), x = (X - mx) / view.k + view.x, y = (Y - my) / view.k + view.y;
    view = { k, x: x - (X - mx) / k, y: y - (Y - my) / k }; redraw();
  }
  const pan = (dx, dy) => { flight = null; view = { ...view, x: view.x - dx / view.k, y: view.y - dy / view.k }; redraw(); };
  function at(X, Y) {
    const [mx, my] = middle(), x = (X - mx) / view.k + view.x, y = (Y - my) / view.k + view.y;
    let best = null, reach = Math.max(70, 14 / view.k) ** 2;
    for (const i in N) { const n = N[i], d = (n[0] - x) ** 2 + (n[1] - y) ** 2; if (d < reach && !isStart(n) && (C.rewards[i] || seen(i))) { reach = d; best = +i; } }
    return best;
  }

  // --- Drawing ---
  const part = (i, now) => { const from = lit.get(i); return from === undefined ? 0 : Math.max(0, Math.min(1, (now - from) / 260)); };
  const has = i => !owned || owned.has(i) || isStart(N[i]);
  const disc = (x, y, r, colour) => { cx.beginPath(); cx.arc(x, y, r, 0, 7); cx.fillStyle = colour; cx.fill(); };
  const hoop = (x, y, r, colour, width) => { cx.beginPath(); cx.arc(x, y, r, 0, 7); cx.lineWidth = width; cx.strokeStyle = colour; cx.stroke(); };
  const line = (path, colour, width) => { cx.strokeStyle = colour; cx.lineWidth = width; cx.stroke(path); };

  function heart(k, dpr) {
    const square = (im, r) => im && cx.drawImage(im, -r, -r, 2 * r, 2 * r), own = C.discs[ascendancy];
    if (own) square(centre(own[2]), ART);
    square(centre("ring"), RING);
    if (turn !== null) { cx.save(); cx.rotate(turn); square(centre("ring-lit"), RING); cx.restore(); }
    if (!quote?.text || k < .11) return;
    cx.font = "italic 64px Fontin, serif"; cx.textAlign = "center"; cx.fillStyle = `rgb(${quote.colour ?? "199,213,255"})`; cx.shadowColor = "#000"; cx.shadowBlur = 12 * dpr;
    const lines = [""];
    for (const word of quote.text.split(" ")) { if (cx.measureText(lines.at(-1) + word).width > 1000) lines.push(""); lines[lines.length - 1] += `${word} `; }
    lines.forEach((l, i) => cx.fillText(l.trim(), 0, 960 + i * 74));
    cx.shadowBlur = 0; cx.shadowColor = "transparent";
  }

  function passive(i, n, p, px, now) {
    const { columns, size, file } = T.icons, sheet = image(`${ASSETS}/icons/${file}`), k = view.k;
    const least = !p ? 0 : (big(n) ? n[5] ? 6 : 10 : 3) * px, swell = p && p < 1 ? 1 + .5 * Math.sin(Math.PI * p) : 1; // stays visible from afar
    const r = Math.max(n[5] ? big(n) ? 70 : 46 : RADIUS[n[2]] ?? 34, least) * swell, frame = r * (SPAN[n[2]] ?? 1.45);
    if (r * k > 6 && sheet) {
      const own = p && pictures.get(i) && image(icon(pictures.get(i)));
      disc(n[0], n[1], r * 1.1, "#08080a");
      if (own || n[7] >= 0) {
        cx.save(); cx.globalAlpha = p || .4; cx.beginPath(); cx.arc(n[0], n[1], r, 0, 7); cx.clip();
        if (own) cx.drawImage(own, n[0] - r, n[1] - r, 2 * r, 2 * r); else cx.drawImage(sheet, n[7] % columns * size, Math.floor(n[7] / columns) * size, size, size, n[0] - r, n[1] - r, 2 * r, 2 * r);
        cx.restore();
      }
      const frames = n[5] && C.discs[n[5]] && centre(`${C.discs[n[5]][2]}-frames`), cell = 216;
      if (frames) { const q = big(n) ? 108 : 100; cx.drawImage(frames, (!p ? 2 : has(i) ? 0 : 1) * cell, big(n) ? 0 : cell, cell, cell, n[0] - q, n[1] - q, 2 * q, 2 * q); }
      else { const im = image(`${ASSETS}/frames/${big(n) ? n[2].toLowerCase() : "normal"}${!p ? "-off" : has(i) ? "" : "-next"}.webp`); if (im) cx.drawImage(im, n[0] - frame, n[1] - frame, 2 * frame, 2 * frame); }
    } else if (p) disc(n[0], n[1], r, has(i) ? "#e8c98d" : "#b5764f");
    const jewel = jewels.get(i), stone = jewel && image(jewel.picture);
    if (stone) { // faint while it is still to find
      const q = Math.max(r, 11 * px) * 1.64 / Math.max(stone.naturalWidth, stone.naturalHeight), w = stone.naturalWidth * q, h = stone.naturalHeight * q;
      cx.globalAlpha = !p ? .35 : jewel.worn ? 1 : .6; cx.drawImage(stone, n[0] - w / 2, n[1] - h / 2, w, h); cx.globalAlpha = 1;
    }
    if (found.has(i)) hoop(n[0], n[1], Math.max(frame, 7 * px), "#6fc3e8", Math.max(10, 2.5 * px));
    if (i === mark) hoop(n[0], n[1], frame + 6 * px, "#f6e6b4", 3 * px);
  }

  function frame() {
    queued = false;
    const w = cv.clientWidth, h = cv.clientHeight, dpr = Math.min(2, devicePixelRatio || 1), now = performance.now();
    if (!cv.isConnected || !w || !h || !idle) return;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    if (flight) {
      const t = Math.min(1, (now - flight.at) / 850), e = t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2, { from, to } = flight;
      view = { x: from.x + (to.x - from.x) * e, y: from.y + (to.y - from.y) * e, k: from.k * (to.k / from.k) ** e };
      if (t === 1) flight = null;
    }
    const { x, y, k } = view, px = 1 / k, [mx, my] = middle(), left = x - mx * px - 150, top = y - my * px - 150;
    const inside = (X, Y) => X > left && Y > top && X < left + w * px + 300 && Y < top + h * px + 300;
    cx.setTransform(1, 0, 0, 1, 0, 0); cx.clearRect(0, 0, cv.width, cv.height); cx.setTransform(dpr * k, 0, 0, dpr * k, dpr * (mx - x * k), dpr * (my - y * k));
    heart(k, dpr);
    const art = k > .035 && centre("clusters");
    if (art) {
      const { columns, size } = C.art; cx.globalCompositeOperation = "lighter";
      for (const g of groups) if (inside(g.x, g.y)) {
        cx.globalAlpha = g.by.some(i => part(i, now) >= 1) ? .95 : k > .1 ? .3 : .14;
        cx.drawImage(art, g.art % columns * size, Math.floor(g.art / columns) * size, size, size, g.x - GROUP, g.y - GROUP, 2 * GROUP, 2 * GROUP);
      }
      cx.globalAlpha = 1; cx.globalCompositeOperation = "source-over";
    }
    line(idle, "#5c4a2c", Math.max(8, px)); cx.fillStyle = "#4a4436"; cx.fill(dots); line(ground, "#0a0908", Math.max(18, px));
    const medals = k > .05 && centre("rewards"), written = medals && centre("numbers");
    if (medals) for (const [i, [place]] of Object.entries(C.rewards)) {
      const n = N[i], gift = gifts.get(+i), { columns, size } = C.sheet;
      if (!n || !inside(n[0], n[1])) continue;
      cx.globalAlpha = gift?.lit ? 1 : .35;
      cx.drawImage(medals, place % columns * size, Math.floor(place / columns) * size, size, size, n[0] - GIFT, n[1] - GIFT, 2 * GIFT, 2 * GIFT);
      if (gift?.number && written) cx.drawImage(written, (gift.number - 1) * size, 0, size, size, n[0] - GIFT, n[1] - GIFT, 2 * GIFT, 2 * GIFT);
      cx.globalAlpha = 1;
      if (+i === mark) hoop(n[0], n[1], GIFT + 6 * px, "#f6e6b4", 3 * px);
    }
    const done = new Path2D(), ahead = new Path2D();
    for (const [a, b, s] of way) {
      const back = (depth.get(a) ?? 0) > (depth.get(b) ?? 0), [from, to] = back ? [b, a] : [a, b];
      if (!lit.has(from) || !lit.has(to)) continue;
      const p = part(to, now);
      if (p > 0) trace(has(from) && has(to) ? done : ahead, s, p, back);
    }
    line(ahead, "#8a5a3c", Math.max(18, 2 * px)); line(done, "#5a3d18", Math.max(26, 3 * px)); line(done, "#e0b86a", Math.max(12, 1.8 * px));
    if (first) { const n = N[first], im = centre("start"); if (im) cx.drawImage(im, n[0] - 45, n[1] - 45, 90, 90); }
    if (trail.size) { const glow = new Path2D(); for (const [a, b, s] of T.edges) if (trail.has(a) && trail.has(b)) trace(glow, s); line(glow, "#f6e6b4", Math.max(22, 4 * px)); }
    if (k > CLOSE) for (const i in N) { const n = N[i]; if (!lit.has(+i) && !isStart(n) && inside(n[0], n[1]) && seen(i)) passive(+i, n, 0, px, now); }
    for (const over of [false, true]) for (const i of lit.keys()) { const n = N[i], p = part(i, now); if (p && !isStart(n) && !C.rewards[i] && big(n) === over && inside(n[0], n[1])) passive(i, n, p, px, now); }
    if (k <= CLOSE) for (const i of new Set([...found, ...mark === null ? [] : [mark]])) if (!lit.has(i) && !C.rewards[i]) passive(i, N[i], 0, px, now);
    if (numbers.size && k > .045) { // the order to take them in, always the same size on screen
      cx.font = `${15 * px}px Hanken, sans-serif`; cx.textAlign = "center"; cx.textBaseline = "middle";
      for (const [i, no] of numbers) {
        const n = N[i];
        if (!n || !inside(n[0], n[1]) || n[5] && n[5] !== ascendancy) continue;
        const r = Math.max(RADIUS[n[2]] ?? 34, 8 * px), X = n[0] + r + 5 * px, Y = n[1] - r - 5 * px;
        disc(X, Y, 12 * px, "#1a140a"); hoop(X, Y, 12 * px, "#c9a25a", 1.5 * px); cx.fillStyle = "#f6e6b4"; cx.fillText(no, X, Y + px);
      }
      cx.textBaseline = "alphabetic";
    }
    // Where a passive is on screen, and how large, for what the page keeps beside it
    follow?.(i => { const n = N[i]; return [mx + (n[0] - x) * k, my + (n[1] - y) * k, (C.rewards[i] ? GIFT : (RADIUS[n[2]] ?? 34) * 1.6) * k]; });
    if (flight || now < growth) redraw();
  }
  new ResizeObserver(redraw).observe(cv);

  return {
    canvas: cv, pads, load, setAct, show, zoom, pan, at, redraw, isStart, big, links,
    mount() { $("main").before(cv); redraw(); },
    // {found, trail, numbers, gifts, jewels, mark, follow}: only what is given changes
    mark(what) { ({ found, trail, numbers, gifts, jewels, mark, follow } = { found, trail, numbers, gifts, jewels, mark, follow, ...what }); redraw(); },
    get members() { return Object.keys(N).filter(i => N[i][5] && N[i][5] === ascendancy).map(Number); },
    get scale() { return view.k; }, FARTHEST, CLOSEST,
  };
})();
