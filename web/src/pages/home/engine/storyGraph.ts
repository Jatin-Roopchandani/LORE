// The story map: names lit on it, the pill that flies from a word to its place, and the links that then draw.
import { HOME, PersonOrPlace } from "../../../messages";
import { EDGES, LIFT_ORDER, NODES, ON_AT_FIRST } from "../graphData";
import { animate, Bag, part, parts } from "./dom";

const CENTRED = "translate(-50%,-50%)";
const EASE = "cubic-bezier(.2,.8,.2,1)";

export interface GraphHost {
  phone(): boolean;
  reduced: boolean;
  turned(): boolean;              // the story spread is no longer lying flat
  lit(name: string): void;        // a name has just been lifted
}

export function createStoryGraph(root: HTMLElement, bag: Bag, host: GraphHost) {
  const book = part(root, "book");
  const view = (strip: boolean) => {
    const box = part(root, strip ? "graph-strip" : "graph-full");
    return { strip, box, nodes: parts(box, "node"), lines: parts<SVGLineElement>(box, "line"), labels: parts<HTMLButtonElement>(box, "label") };
  };
  type View = ReturnType<typeof view>;
  const views = [view(false), view(true)];
  const names = parts<HTMLButtonElement>(root, "name");
  const sentences = parts(root, "sentence");
  const lit = new Set<PersonOrPlace>(host.reduced ? [...ON_AT_FIRST, ...LIFT_ORDER] : ON_AT_FIRST);
  const landing = new Set<PersonOrPlace>();
  const flights = new Map<PersonOrPlace, { timer: number; layer?: HTMLElement }>();
  let lastLift = 0, step = 0;

  const index = (id: PersonOrPlace) => NODES.findIndex((n) => n.id === id);
  const onMap = (id: PersonOrPlace) => lit.has(id) && !landing.has(id);

  function update() {
    for (const v of views) {
      v.nodes.forEach((d, i) => {
        const on = onMap(NODES[i].id);
        d.classList.toggle("is-on", on);
        d.setAttribute("aria-hidden", String(!on));
      });
      EDGES.forEach((e, i) => {
        const on = onMap(e.from) && onMap(e.to);
        v.lines[i].classList.toggle("is-on", on);
        v.labels[i].classList.toggle("is-on", on);
        v.labels[i].tabIndex = on ? 0 : -1;
      });
    }
    for (const b of names) {
      const on = lit.has(b.dataset.name as PersonOrPlace);
      b.classList.toggle("is-lit", on);
      b.setAttribute("aria-pressed", String(on));
    }
    parts(root, "meter").forEach((m, i) => m.classList.toggle("is-on", i < lit.size));
    part(root, "trouble").classList.toggle("is-go", onMap("holmes"));
    part(root, "map-all").textContent = lit.size === NODES.length ? HOME.story.startOver : HOME.story.mapPage;
  }

  function cancel(id: PersonOrPlace) {
    const f = flights.get(id);
    if (f) { bag.clear(f.timer); f.layer?.remove(); flights.delete(id); }
    landing.delete(id);
  }

  function clearFlights() {
    if (!flights.size && !landing.size) return;
    [...flights.keys()].forEach(cancel);
    landing.clear();
    root.querySelectorAll(".hp-release").forEach((e) => e.remove());
    update();
  }

  const make = (className: string, parent: Element, tag = "div") => {
    const el = document.createElement(tag);
    el.className = className;
    parent.append(el);
    return el;
  };

  // The pill that flies IS the node: same classes, same type, placed at the node's spot and scaled down onto the word.
  function fly(id: PersonOrPlace) {
    const v = views[host.phone() ? 1 : 0], node = v.nodes[index(id)], word = names.find((b) => b.dataset.name === id);
    if (host.reduced || host.turned() || !word || typeof node.animate !== "function") return;
    landing.add(id);
    const now = performance.now(), delay = Math.max(0, lastLift + 120 - now);
    lastLift = now + delay;
    const flight: { timer: number; layer?: HTMLElement } = { timer: 0 };
    flights.set(id, flight);
    flight.timer = bag.timeout(() => {
      const origin = book.getBoundingClientRect(), from = word.getBoundingClientRect();
      const pulse = make("hp-release", book);
      Object.assign(pulse.style, { left: `${from.left - origin.left}px`, top: `${from.top - origin.top}px`, width: `${from.width}px`, height: `${from.height}px` });
      animate(pulse, [{ opacity: 0.55, transform: "scale(1)" }, { opacity: 0, transform: "scale(1.25,1.7)" }],
        { duration: 520, easing: "ease-out" }, () => pulse.remove());
      flight.layer = make(`hp-flight ${v.strip ? "hp-strip-type" : "hp-full-type"}`, book);
      flight.layer.style.fontSize = getComputedStyle(v.box).fontSize;
      const pill = node.cloneNode(true) as HTMLElement;
      pill.classList.add("is-on");
      pill.removeAttribute("data-hp");
      flight.layer.append(pill);
      const to = node.getBoundingClientRect(), x = to.left + to.width / 2 - origin.left, y = to.top + to.height / 2 - origin.top;
      pill.style.left = `${x}px`;
      pill.style.top = `${y}px`;
      const dx = from.left + from.width / 2 - origin.left - x, dy = from.top + from.height / 2 - origin.top - y;
      const scale = Math.max(0.55, Math.min(1, from.width / to.width, (from.height / to.height) * 1.15));
      // A shallow arc: points on a quadratic curve, eased as one movement.
      const cx = dx / 2, cy = dy / 2 - Math.min(90, Math.abs(dx) * 0.14 + 18);
      const frames = Array.from({ length: 21 }, (_, k) => {
        const u = k / 20, r = 1 - u, px = r * r * dx + 2 * r * u * cx, py = r * r * dy + 2 * r * u * cy;
        return { transform: `${CENTRED} translate(${px}px,${py}px) scale(${scale + (1 - scale) * u})` };
      });
      animate(pill, frames, { duration: 760, easing: EASE, fill: "both" }, () => land(id, v, flight));
    }, delay);
  }

  // Landing: the real node takes over in the same pixels, settles, nudges its neighbours, then its links draw.
  function land(id: PersonOrPlace, v: View, flight: { layer?: HTMLElement }) {
    flight.layer?.remove();
    flights.delete(id);
    landing.delete(id);
    update();
    const node = v.nodes[index(id)];
    animate(node, [{ transform: `${CENTRED} scale(1.04)` }, { transform: `${CENTRED} scale(.99)`, offset: 0.6 }, { transform: `${CENTRED} scale(1)` }],
      { duration: 320, easing: "ease-out" });
    const ring = make("hp-ring", node, "span");
    animate(ring, [{ opacity: 0.9, transform: "scale(1)" }, { opacity: 0, transform: "scale(1.35,1.9)" }],
      { duration: 700, easing: EASE }, () => ring.remove());
    for (const e of EDGES) {
      const other = e.from === id ? e.to : e.to === id ? e.from : null;
      if (!other || !onMap(other)) continue;
      const m = v.nodes[index(other)], dx = m.offsetLeft - node.offsetLeft, dy = m.offsetTop - node.offsetTop, d = Math.hypot(dx, dy) || 1;
      const push = (by: number) => `${CENTRED} translate(${(dx / d) * by}px,${(dy / d) * by}px)`;
      animate(m, [{ transform: CENTRED }, { transform: push(7), offset: 0.35 }, { transform: push(-2), offset: 0.7 }, { transform: CENTRED }],
        { duration: 520, easing: "ease-out", delay: 40 });
    }
  }

  function set(id: PersonOrPlace, on: boolean) {
    if (on === lit.has(id)) return;
    if (on) { lit.add(id); fly(id); host.lit(HOME.names[id].full); }
    else { lit.delete(id); cancel(id); }
    update();
  }

  const mapAll = () => {
    const on = lit.size !== NODES.length;
    LIFT_ORDER.forEach((id) => set(id, on));
  };

  for (const b of names) bag.listen(b, "click", () => { const id = b.dataset.name as PersonOrPlace; set(id, !lit.has(id)); });
  bag.listen(part(root, "map-all"), "click", mapAll);
  for (const v of views) {
    v.labels.forEach((label, i) => {
      const hot = (on: boolean) => () => {
        v.lines[i].classList.toggle("is-hot", on);
        label.classList.toggle("is-hot", on);
        sentences[EDGES[i].sentence]?.classList.toggle("is-shown", on);
      };
      for (const type of ["mouseenter", "focus", "click"] as const) bag.listen(label, type, hot(true));
      for (const type of ["mouseleave", "blur"] as const) bag.listen(label, type, hot(false));
    });
  }
  bag.add(clearFlights);
  update();

  return {
    clearFlights,
    // Place nodes, lines and quotes for this width.
    layout() {
      const phone = host.phone();
      for (const v of views) {
        const spot = (id: PersonOrPlace) => NODES[index(id)][v.strip ? "strip" : phone ? "phone" : "wide"];
        v.nodes.forEach((d, i) => { const [x, y] = spot(NODES[i].id); d.style.left = `${x}%`; d.style.top = `${y}%`; });
        EDGES.forEach((e, i) => {
          const a = spot(e.from), b = spot(e.to), at = phone ? e.phoneAt : e.wideAt, line = v.lines[i];
          line.setAttribute("x1", `${a[0]}%`); line.setAttribute("y1", `${a[1]}%`);
          line.setAttribute("x2", `${b[0]}%`); line.setAttribute("y2", `${b[1]}%`);
          v.labels[i].style.left = `${a[0] + (b[0] - a[0]) * at}%`;
          v.labels[i].style.top = `${a[1] + (b[1] - a[1]) * at}%`;
        });
        v.box.classList.add("is-laid");
      }
      // The note about Holmes sits level with his node.
      const note = part(root, "trouble"), node = views[0].nodes[index("holmes")], box = views[0].box.parentElement!;
      note.style.top = `${box.offsetTop + node.offsetTop - note.offsetHeight / 2}px`;
    },
    // Lift the first `count` of the story's names and put the rest back (the scroll's pace).
    lift(count: number) {
      while (step < count) set(LIFT_ORDER[step++], true);
      while (step > count) set(LIFT_ORDER[--step], false);
    },
    mapped: () => host.reduced || LIFT_ORDER.every((id) => lit.has(id)),
    untouched: () => lit.size === ON_AT_FIRST.length,
    mapAll,
  };
}
