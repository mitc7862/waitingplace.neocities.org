// The Plant Index as a diagram: one circle per plant, packed by a physics
// simulation (d3-force). It reads the plant cards on the page, so it always
// shows the same plants as the list and follows the same filters. Plants in the
// garden are packed first, inside a labeled boundary; the rest settle around it.
(() => {
  const GAP = 4;       // px between the rings of a circle
  const INNER = 20;    // radius of the innermost ring, which holds the symbol
  const SYMBOL = 20;   // symbol size
  const SPACE = 2.5;   // px of clear space around each circle, so 5 between two
  const MARGIN = 16;   // px between the garden's plants and its boundary
  const STRETCH = 4;   // a small group spreads out to at most this many times its height
  const LABEL = { text: "In the garden", size: 15, width: 117, gap: 9 };   // gap: px between the line and the text
  const SVG = "http://www.w3.org/2000/svg";

  // Rings for a height in feet: 1 ring up to 1 ft, and each ring after that
  // doubles it (2, 4, 8, 16 ft ...). To change the scale, change this line
  // and the key in plants.njk.
  const ringsFor = (feet) => Math.max(1, Math.ceil(Math.log2(feet)) + 1);

  const box = document.querySelector(".plant-diagram");
  const list = document.querySelector(".plant-cards");
  const popup = document.querySelector(".plant-popup");
  const still = matchMedia("(prefers-reduced-motion: reduce)");

  const make = (name, attrs, parent) => {
    const el = document.createElementNS(SVG, name);
    for (const k in attrs) el.setAttribute(k, attrs[k]);
    return parent.appendChild(el);
  };
  // Draws one circle around 0,0 and returns its outer radius
  function draw(g, symbol, inches) {
    const rings = inches ? ringsFor(inches / 12) : 1;
    const radius = INNER + (rings - 1) * GAP;
    for (let i = rings - 1; i >= 0; i--) make("circle", { r: INNER + i * GAP }, g);
    if (!inches) g.classList.add("no-height");
    if (symbol) make("use", { href: `#fs-${symbol}`, x: -SYMBOL / 2, y: -SYMBOL / 2, width: SYMBOL, height: SYMBOL }, g);
    return radius;
  }

  // The key uses the same drawing code
  for (const svg of document.querySelectorAll("[data-key-feet]")) {
    const r = draw(make("g", { class: "plant-dot" }, svg), "", svg.dataset.keyFeet * 12) + 1;
    svg.setAttribute("viewBox", `${-r} ${-r} ${r * 2} ${r * 2}`);
    svg.setAttribute("width", r * 2);
  }

  // Positions are measured from the center of the box. The drawing is at full
  // size unless the garden is wider than the box, as on phones; then it shrinks
  // to fit. "room" is the width the circles have, and "view" moves toward it.
  let svg, sim, nodes, width = 0, height = 0, room = 0, view = 0;
  const garden = { r: 0, y: 0, toR: 0, toY: 0 };   // the boundary circle

  function build() {
    const stage = document.createElement("div");
    stage.className = "diagram-stage";
    box.firstElementChild.append(stage);
    svg = make("svg", { role: "img", "aria-label": "Plants as packed circles. The list view has the same plants as text." }, stage);
    nodes = [...list.children].map((card) => {
      const g = make("g", { class: `plant-dot is-${card.dataset.status}` }, svg);
      const node = { card, g, garden: "garden" in card.dataset, r: 0, full: draw(g, card.dataset.symbol, +card.dataset.height), on: false };
      g.plant = node;
      return node;
    });

    // The boundary is a drawing of its own on top, so it can turn (see style.css)
    // without redrawing the plants. Its label is typed along an invisible circle.
    garden.ring = make("svg", { class: "garden-ring", "aria-hidden": "true" }, stage);
    garden.line = make("path", { class: "garden-line" }, garden.ring);
    garden.path = make("path", { id: "garden-path", fill: "none" }, garden.ring);
    garden.label = make("text", { class: "garden-label", dy: "0.32em", "font-size": LABEL.size }, garden.ring);
    make("textPath", { href: "#garden-path", startOffset: "50%" }, garden.label).textContent = LABEL.text;

    // Start in loose rows, in list order
    width = view = svg.getBoundingClientRect().width;
    let x = 0, y = 0, row = 0;
    for (const n of nodes) {
      const d = n.full * 2 + 6;
      if (x + d > width) { x = 0; y += row; row = 0; }
      n.x = x + d / 2; n.y = y + d / 2;
      x += d; row = Math.max(row, d);
    }
    for (const n of nodes) { n.x -= width / 2; n.y -= (y + row) / 2; }

    // Each circle is on a spring to its spot, stronger for larger circles, and they bump into each other on
    // the way. Bumping fades as things calm down, so every circle arrives.
    sim = d3.forceSimulation([])
      .alphaDecay(0.018)
      .velocityDecay(0.18)
      .force("spring", () => {
        for (const n of sim.nodes()) {
          if (!n.on) continue;
          const pull = 0.02 * (n.full / INNER) ** 1.5;
          n.vx += (n.toX - n.x) * pull;
          n.vy += (n.toY - n.y) * pull;
        }
      })
      .force("collide", d3.forceCollide().iterations(3))
      .on("tick", step)
      .stop();
    new ResizeObserver(() => {
      const now = svg.getBoundingClientRect().width;
      if (box.hidden || now === width) return;
      width = now;
      run(0.6);
    }).observe(box);
  }

  // Give each circle a spot: the free place nearest the center, not too far from
  // where it is now. The largest choose first, so they end up in the middle and
  // the small ones fill in around them. "placed" is what they have to avoid, and
  // "distance" decides what counts as near the center, which shapes the group.
  function place(group, placed, half, distance) {
    const fromCenter = (n) => distance(n.x, n.y, n.full);
    for (const n of group.sort((a, b) => b.full - a.full || fromCenter(a) - fromCenter(b))) {
      const r = n.full + SPACE;
      let best = Infinity;
      const consider = (x, y) => {
        const cost = distance(x, y, r) + Math.hypot(x - n.x, y - n.y) * 0.1;
        if (cost < best) { best = cost; n.toX = x; n.toY = y; }
      };
      const side = half - r;
      for (let x = -side; x <= side; x += 4) {
        // Heights already taken at this x, from the top down
        const taken = [];
        for (const p of placed) {
          const reach = r + p.full + SPACE, dx = Math.abs(x - p.toX);
          if (dx < reach) {
            const h = Math.sqrt(reach * reach - dx * dx);
            taken.push([p.toY - h, p.toY + h]);
          }
        }
        // The nearest free heights below and above the middle
        let down = 0, up = 0;
        taken.sort((a, b) => a[0] - b[0]);
        for (const [from, to] of taken) if (from < down && to > down) down = to;
        taken.sort((a, b) => b[1] - a[1]);
        for (const [from, to] of taken) if (to > up && from < up) up = from;
        consider(x, down);
        consider(x, up);
      }
      placed.push(n);
    }
  }

  const round = (x, y) => Math.hypot(x, y);

  // Distance for a group that fills the box: a rectangle with soft corners, as
  // wide as the box and as tall as the circles need
  function boxShape(group) {
    const area = group.reduce((sum, n) => sum + Math.PI * (n.full + SPACE) ** 2, Math.PI * garden.toR ** 2) / 0.8;
    const w = Math.min(room, Math.sqrt(area * STRETCH));
    const h = Math.max(area / w, garden.toR * 2);
    return (x, y, r) => (((Math.abs(x) + r) / w) ** 6 + ((Math.abs(y) + r) / h) ** 6) ** (1 / 6) * Math.sqrt(w * h);
  }

  // The smallest circle around a group: step toward whatever sticks out furthest
  function enclose(group) {
    let x = 0, y = 0;
    const reach = (n) => Math.hypot(n.toX - x, n.toY - y) + n.full;
    const furthest = () => group.reduce((a, b) => (reach(b) > reach(a) ? b : a));
    for (let step = 0.2; step > 0.0005; step *= 0.97) {
      const n = furthest();
      x += (n.toX - x) * step;
      y += (n.toY - y) * step;
    }
    return { x, y, r: reach(furthest()) };
  }

  function pack() {
    const on = nodes.filter((n) => n.on), inside = on.filter((n) => n.garden);
    const around = [];
    garden.toR = 0;
    room = width;
    if (inside.length) {
      place(inside, [], 400, round);
      const c = enclose(inside);
      for (const n of inside) { n.toX -= c.x; n.toY -= c.y; }
      // When the drawing shrinks, the label takes up more of it, so leave more margin
      const shrink = Math.max(1, (c.r + MARGIN) * 2 / width);
      garden.toR = Math.max(c.r + MARGIN * shrink, LABEL.width * 0.6);
      room = Math.max(width, garden.toR * 2 + 4);
      // The rest keep clear of the boundary, with room for the label to pass
      around.push({ toX: 0, toY: 0, full: garden.toR + LABEL.size * 0.5 * (room / width) });
    }
    const rest = on.filter((n) => !n.garden);
    place(rest, around, room / 2, boxShape(rest));

    // Center it all from top to bottom
    const all = [...on, ...(inside.length ? [{ toY: 0, full: garden.toR }] : [])];
    const middle = all.length && (Math.min(...all.map((n) => n.toY - n.full)) + Math.max(...all.map((n) => n.toY + n.full))) / 2;
    for (const n of on) n.toY -= middle;
    garden.toY = -middle;
  }

  // Circles grow and shrink toward their size, and stay inside the box
  function settle() {
    let gone = false;
    view += (room - view) * 0.1;
    garden.r += (garden.toR - garden.r) * 0.1;
    garden.y += (garden.toY - garden.y) * 0.1;
    for (const n of sim.nodes()) {
      const goal = n.on ? n.full : 0;
      n.r += (goal - n.r) * 0.14;
      if (Math.abs(goal - n.r) < 0.3) n.r = goal;
      if (!n.on && !n.r) gone = true;
      const side = view / 2 - n.r - 1;
      if (Math.abs(n.x) > side) { n.x = Math.sign(n.x) * side; n.vx = 0; }
    }
    if (gone) {
      sim.nodes().forEach((n) => { if (!n.on && !n.r) n.g.remove(); });
      sim.nodes(sim.nodes().filter((n) => n.on || n.r));
    }
    sim.force("collide").radius((n) => n.r + SPACE).strength(Math.min(0.8, sim.alpha() * 3));
  }
  function paint() {
    let reach = 0;
    for (const n of sim.nodes()) {
      n.g.setAttribute("transform", `translate(${n.x.toFixed(2)} ${n.y.toFixed(2)}) scale(${(n.r / n.full).toFixed(3)})`);
      reach = Math.max(reach, Math.abs(n.y) + n.r);
    }
    const scale = width / view;
    if (garden.r > 1) reach = Math.max(reach, Math.abs(garden.y) + garden.r + LABEL.size / scale);

    // The box grows at once to hold every circle, and shrinks gently
    const need = reach * 2 + 2;
    height = need > height || still.matches ? need : height + (need - height) * 0.1;
    svg.setAttribute("height", height * scale);
    svg.setAttribute("viewBox", `${-view / 2} ${-height / 2} ${view} ${height}`);

    // The boundary, in screen pixels. The line is open where the label goes.
    const r = garden.r * scale, size = (r + LABEL.size) * 2;
    if (r > 1) {
      const half = Math.min(3, (LABEL.width / 2 + LABEL.gap) / r);
      const x = Math.sin(half) * r, y = -Math.cos(half) * r;
      garden.line.setAttribute("d", `M${x} ${y}A${r} ${r} 0 ${half < Math.PI / 2 ? 1 : 0} 1 ${-x} ${y}`);
      garden.path.setAttribute("d", `M0 ${r}A${r} ${r} 0 0 1 0 ${-r}A${r} ${r} 0 0 1 0 ${r}`);
      garden.ring.setAttribute("viewBox", `${-size / 2} ${-size / 2} ${size} ${size}`);
      Object.assign(garden.ring.style, {
        width: `${size}px`, height: `${size}px`,
        left: `${(width - size) / 2}px`,
        top: `${svg.getBoundingClientRect().height / 2 + garden.y * scale - size / 2}px`,
      });
    }
    // Fades in and out with the circle
    garden.ring.style.opacity = Math.max(0, Math.min(1, r / 60 - 0.2));
  }
  function step() { settle(); paint(); }

  function run(alpha) {
    pack();
    sim.alpha(Math.max(sim.alpha(), alpha));
    if (!still.matches) return sim.restart();
    sim.stop();
    while (sim.alpha() > sim.alphaMin()) { sim.tick(); settle(); }
    paint();
  }

  // Match the filters: plants that no longer fit shrink away and the rest close the gap
  function update() {
    hide();
    if (box.hidden) return sim?.stop();
    const first = !svg;
    if (first) build();
    const before = new Set(sim.nodes());
    for (const n of nodes) {
      n.on = !n.card.hidden;
      if (n.on && !before.has(n)) { n.vx = n.vy = 0; svg.append(n.g); }
    }
    sim.nodes(nodes.filter((n) => n.on || before.has(n)));
    settle();
    run(first ? 1 : 0.8);
  }

  /* ---------- The card that pops up over a circle ---------- */

  let shown = null, timer;

  function show(node) {
    clearTimeout(timer);
    if (shown === node) return;
    hide();
    shown = node;
    node.g.classList.add("is-open");
    const card = node.card.cloneNode(true);
    // The list's card has the same ids, so rename them in this copy
    const credit = card.querySelector("[popover]");
    if (credit) {
      credit.id += "-popup";
      card.querySelector("[popovertarget]").setAttribute("popovertarget", credit.id);
    }
    popup.replaceChildren(card);
    popup.hidden = false;
    popup.scrollTop = 0;
    position(node.g.getBoundingClientRect());
  }

  // Beside the circle if there is room, otherwise above or below it.
  // It touches the circle, so the pointer can move onto the card.
  function position(c) {
    const M = 8, vw = document.documentElement.clientWidth, vh = innerHeight;
    const clamp = (v, max) => Math.max(M, Math.min(v, max));
    popup.style.maxHeight = `${vh - M * 2}px`;
    const w = popup.offsetWidth;
    const middle = c.top + c.height / 2;
    let left, top;
    if (c.right + w + M <= vw || c.left - w - M >= 0) {
      left = c.right + w + M <= vw ? c.right - 2 : c.left - w + 2;
      top = clamp(middle - popup.offsetHeight / 2, vh - popup.offsetHeight - M);
    } else {
      const below = vh - c.bottom > c.top;
      popup.style.maxHeight = `${(below ? vh - c.bottom : c.top) - M}px`;
      left = clamp(c.left + c.width / 2 - w / 2, vw - w - M);
      top = below ? c.bottom - 2 : c.top - popup.offsetHeight + 2;
    }
    popup.style.left = `${left}px`;
    popup.style.top = `${top}px`;
  }

  function hide() {
    clearTimeout(timer);
    shown?.g.classList.remove("is-open");
    shown = null;
    popup.hidden = true;
  }
  const hideSoon = () => { clearTimeout(timer); timer = setTimeout(hide, 150); };
  const plantAt = (e) => e.target.closest?.(".plant-diagram .plant-dot")?.plant;

  box.addEventListener("pointerover", (e) => {
    if (e.pointerType === "touch") return;
    const node = plantAt(e);
    if (node) show(node); else hideSoon();
  });
  box.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") hideSoon(); });
  popup.addEventListener("pointerenter", () => clearTimeout(timer));
  popup.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") hideSoon(); });
  // Touch screens: tap a circle to open its card, tap anywhere else to close it
  document.addEventListener("click", (e) => {
    const node = plantAt(e);
    if (node) show(node);
    else if (!popup.contains(e.target)) hide();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") hide(); });
  addEventListener("scroll", hide, { passive: true });

  document.addEventListener("plants:change", update);
  update();
})();
