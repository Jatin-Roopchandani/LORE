// The book's pages: which are showing, the turning leaf, and the sizing that fits them to the window.
import { HOME } from "../../../messages";
import { Bag, part, parts } from "./dom";
import { bookEnd, bookSize, clamp, easeOut, restY, spreadAt, turnMs } from "./scrollMath";
import { placeAsk } from "./askPlacement";
import { typeset } from "./typeset";

export interface PagerHost {
  phone(): boolean;
  reduced: boolean;
  turning(): void;                 // a leaf has left the flat
  flat(shown: number): void;       // called each frame while not being dragged, on wide screens
  fitted(): void;                  // the book has been resized
}

export function createPager(root: HTMLElement, bag: Bag, host: PagerHost) {
  const scene = part(root, "scene"), stick = part(root, "stick"), desk = part(root, "desk"), frame = part(root, "frame");
  const book = part(root, "book"), corner = part(root, "corner"), live = part(root, "live"), controls = part(root, "controls");
  const pages = parts(book, "page");
  const shades = pages.map((p) => part(p, "shade"));
  const tabs = parts<HTMLButtonElement>(controls, "tab");
  const previous = part<HTMLButtonElement>(controls, "previous"), next = part<HTMLButtonElement>(controls, "next");
  const s = {
    width: 0, vh: 0, one: host.phone(), shown: 0, goal: 0, current: -1, key: "",
    from: 0, started: 0, duration: 0, raf: 0, then: 0, dragging: false, lastY: window.scrollY,
  };
  const count = () => (s.one ? pages.length : pages.length / 2);

  function clear() {
    pages.forEach((p, i) => {
      p.classList.remove("is-shown", "is-left", "is-right", "is-leaf");
      p.style.transform = p.style.zIndex = "";
      shades[i].style.opacity = "";
    });
    book.classList.remove("is-turning");
  }

  function place(i: number, side: "is-left" | "is-right", z: number) {
    const p = pages[i];
    p.classList.add("is-shown", side);
    p.style.zIndex = String(z);
    return p;
  }

  const shade = (i: number, opacity: number) => { shades[i].style.opacity = String(opacity); };

  // Draw the book at position u. Which pages are live changes only when the leaf does; each frame is transform
  // and opacity.
  function paint(u: number) {
    const n = Math.round(u), moving = Math.abs(u - n) > 0.001, k = moving ? Math.floor(u) : n, key = (moving ? "t" : "r") + k;
    if (key !== s.key) {
      s.key = key;
      clear();
      if (!moving) {
        if (s.one) place(k, "is-right", 1);
        else { place(2 * k, "is-left", 1); place(2 * k + 1, "is-right", 1); }
        bag.frame(() => pages.forEach((p) => { if (p.classList.contains("is-shown")) p.classList.add("is-inked"); }));
      } else {
        book.classList.add("is-turning");
        host.turning();
        if (s.one) { place(k + 1, "is-right", 1); place(k, "is-right", 3).classList.add("is-leaf"); }
        else {
          place(2 * k, "is-left", 1);
          place(2 * k + 3, "is-right", 1);
          place(2 * k + 1, "is-right", 3).classList.add("is-leaf");
          place(2 * k + 2, "is-left", 4).classList.add("is-leaf");
        }
      }
    }
    if (!moving) return;
    const q = u - k;
    if (s.one) {
      pages[k].style.transform = `rotateY(${-104 * q}deg)`;
      shade(k, q * 0.9);
      shade(k + 1, (1 - q) * 0.45);
    } else {
      const arc = Math.sin(Math.PI * q);
      pages[2 * k + 1].style.transform = `rotateY(${-180 * q}deg)`;
      pages[2 * k + 2].style.transform = `rotateY(${180 * (1 - q)}deg)`;
      shade(2 * k + 1, arc * 0.75);
      shade(2 * k + 2, arc * 0.75);
      shade(2 * k, q * 0.4);
      shade(2 * k + 3, (1 - q) * 0.4);
    }
  }

  function arrive(n: number) {
    if (n === s.current) return;
    const was = s.current;
    s.current = n;
    const open = s.one ? [n] : [2 * n, 2 * n + 1];
    pages.forEach((p, i) => { p.inert = !open.includes(i); });
    const spread = s.one ? Math.floor(n / 2) : n;
    tabs.forEach((b, i) => {
      b.setAttribute("aria-current", String(i === spread));
      if (i !== spread) return;
      const strip = b.parentElement!;
      strip.scrollLeft = b.offsetLeft - strip.offsetLeft - strip.clientWidth / 2 + b.offsetWidth / 2;
    });
    previous.disabled = n === 0;
    next.disabled = n === count() - 1;
    corner.hidden = n === count() - 1;
    if (was >= 0) live.textContent = HOME.book.turned(HOME.book.spreads[spread]);
  }

  function step(now: number) {
    s.raf = 0;
    const dt = Math.min(120, now - s.then || 16);
    s.then = now;
    if (!s.one && !s.dragging) host.flat(s.shown);
    if (!s.dragging && s.shown !== s.goal) {
      if (host.reduced) s.shown = s.goal;
      else if (s.one) {
        s.shown += (s.goal - s.shown) * (1 - Math.exp(-dt / 110));
        if (Math.abs(s.goal - s.shown) < 0.002) s.shown = s.goal;
      } else {
        const k = s.duration ? clamp((now - s.started) / s.duration, 0, 1) : 1;
        s.shown = k < 1 ? s.from + (s.goal - s.from) * easeOut(k) : s.goal;
      }
    }
    paint(s.shown);
    if (!s.dragging && s.shown !== s.goal) kick();
    else s.then = 0;
  }

  function kick() { if (!s.raf) s.raf = bag.frame(step); }

  // Head for spread n from wherever the leaf is now: a second input retargets at once, nothing queues.
  function show(n: number) {
    if (n !== s.goal) {
      s.goal = n;
      s.from = s.shown;
      s.started = performance.now();
      s.duration = host.reduced ? 0 : turnMs(Math.abs(n - s.from));
    }
    arrive(n);
    kick();
  }

  const scrollTo = (top: number) => window.scrollTo({ top, behavior: "instant" });

  function jump(n: number) {
    const to = clamp(n, 0, count() - 1);
    if (!s.one) {
      s.lastY = restY(to, s.vh);
      scrollTo(s.lastY);
    }
    show(to); // a turn begun from a half-scrolled story starts from the flat page
  }

  function fit() {
    const wasOne = s.one, spread = Math.max(0, Math.round(s.shown)), oldVh = s.vh, oldY = window.scrollY,
      oldEnd = bookEnd(oldVh), first = s.current < 0;
    s.one = host.phone();
    let n = wasOne === s.one ? spread : s.one ? spread * 2 : Math.floor(spread / 2);
    s.vh = stick.offsetHeight;
    scene.style.height = s.one ? "" : `${s.vh + bookEnd(s.vh)}px`;
    const size = bookSize(desk.clientWidth, desk.clientHeight, s.one);
    s.width = size.page;
    for (const el of [book, frame]) {
      el.style.width = `${size.width}px`;
      el.style.height = `${size.height}px`;
    }
    book.style.setProperty("--mg", `${size.margin}px`);
    s.key = "";
    clear();
    placeAsk(root, s.one);
    typeset(pages, s.one, size.page, size.height);
    placeAsk(root, s.one);
    // Keep the reader where they were: same spread, or the same distance below the book.
    if (s.one && !wasOne && !first && oldY <= oldEnd + 2) scrollTo(0);
    if (!s.one) {
      if (first) n = spreadAt(window.scrollY, s.vh, false);
      else if (wasOne || s.vh !== oldVh) {
        const below = !wasOne && oldY > oldEnd + 2;
        scrollTo(below ? bookEnd(s.vh) + oldY - oldEnd : n === 0 && !wasOne ? (oldY * s.vh) / oldVh : restY(n, s.vh));
      }
    }
    s.shown = s.goal = n;
    s.lastY = window.scrollY;
    s.current = -1;
    arrive(n);
    paint(n);
    host.fitted();
  }

  return {
    pages, count, fit, show, jump, kick,
    // One page on or back from where the book is heading.
    go(dir: number) {
      const n = clamp(s.goal + dir, 0, count() - 1);
      if (n !== s.goal) jump(n);
    },
    // Scrollbar, keys, touch and links move natively; the page follows the position.
    followScroll() {
      if (s.one) return;
      const y = window.scrollY, down = y >= s.lastY;
      s.lastY = y;
      if (!s.dragging) show(spreadAt(y, s.vh, down));
    },
    // A finger (or the mouse) holding a page.
    grab() { s.dragging = true; return s.current; },
    drag(position: number) { s.shown = position; kick(); },
    release(to: number | null) {
      s.dragging = false;
      if (to === null) return;
      s.goal = -1;
      jump(to);
    },
    offset: (base: number) => s.shown - base,
    one: () => s.one,
    pageWidth: () => s.width,
    goal: () => s.goal,
    shown: () => s.shown,
    viewport: () => s.vh,
  };
}

export type Pager = ReturnType<typeof createPager>;
