// The Plant Index as a diagram: one circle per plant, packed by a physics
// simulation (d3-force). It reads the plant cards on the page, so it always
// shows the same plants as the list and follows the same filters.
(() => {
  const GAP = 4;       // px between the rings of a circle
  const INNER = 20;    // radius of the innermost ring, which holds the symbol
  const SYMBOL = 20;   // symbol size
  const SPACE = 2.5;   // px of clear space around each circle, so 5 between two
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

  // Positions are measured from the center of the box
  let svg, sim, nodes, width = 0, height = 0;

  function build() {
    svg = make("svg", { role: "img", "aria-label": "Plants as packed circles. The list view has the same plants as text." }, box.firstElementChild);
    nodes = [...list.children].map((card) => {
      const g = make("g", { class: `plant-dot is-${card.dataset.status}` }, svg);
      const node = { card, g, r: 0, full: draw(g, card.dataset.symbol, +card.dataset.height), on: false };
      g.plant = node;
      return node;
    });

    // Start in loose rows, in list order
    width = svg.getBoundingClientRect().width;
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
  // the small ones fill in around them.
  function pack() {
    const placed = [];
    const fromCenter = (n) => Math.hypot(n.x, n.y);
    for (const n of nodes.filter((n) => n.on).sort((a, b) => b.full - a.full || fromCenter(a) - fromCenter(b))) {
      const r = n.full + SPACE;
      let best = Infinity;
      const consider = (x, y) => {
        const cost = Math.hypot(x, y) + Math.hypot(x - n.x, y - n.y) * 0.1;
        if (cost < best) { best = cost; n.toX = x; n.toY = y; }
      };
      const side = width / 2 - r;
      for (let x = -side; x <= side; x += 4) {
        // Heights already taken at this x, from the top down
        const taken = [];
        for (const p of placed) {
          const reach = r + p.full + SPACE, dx = Math.abs(x - p.toX);
          if (dx < reach) {
            const half = Math.sqrt(reach * reach - dx * dx);
            taken.push([p.toY - half, p.toY + half]);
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
    // Center the group from top to bottom
    const middle = (Math.min(...placed.map((n) => n.toY - n.full)) + Math.max(...placed.map((n) => n.toY + n.full))) / 2;
    for (const n of placed) n.toY -= middle;
  }

  // Circles grow and shrink toward their size, and stay inside the box
  function settle() {
    let gone = false;
    for (const n of sim.nodes()) {
      const goal = n.on ? n.full : 0;
      n.r += (goal - n.r) * 0.14;
      if (Math.abs(goal - n.r) < 0.3) n.r = goal;
      if (!n.on && !n.r) gone = true;
      const side = width / 2 - n.r - 1;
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
    // The box grows at once to hold every circle, and shrinks gently
    const need = reach * 2 + 2;
    height = need > height || still.matches ? need : height + (need - height) * 0.1;
    svg.setAttribute("height", height);
    svg.setAttribute("viewBox", `${-width / 2} ${-height / 2} ${width} ${height}`);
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
    place(node.g.getBoundingClientRect());
  }

  // Beside the circle if there is room, otherwise above or below it.
  // It touches the circle, so the pointer can move onto the card.
  function place(c) {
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
