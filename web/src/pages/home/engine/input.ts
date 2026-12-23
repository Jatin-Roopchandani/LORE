// What the reader does: wheel, scroll, keys, the page buttons, and a finger or mouse on the page.
import { Bag, part, parts } from "./dom";
import { Pager } from "./pager";
import { bookEnd, dragTarget, clamp, restY } from "./scrollMath";
import { Aim, newGesture, positionFor, readWheel, sectionRanges, wheelAction } from "./wheel";

// A pointer on these is meant for them, not for turning the page.
const OWN_CLICKS = 'a,button,pre,input,[data-hp="ask"]';

export function bindInput(root: HTMLElement, bag: Bag, pager: Pager, options: { reduced: boolean; mapped: () => boolean }) {
  const book = part(root, "book"), controls = part(root, "controls");
  const smooth: ScrollBehavior = options.reduced ? "instant" : "smooth";

  bag.listen(controls, "click", (e) => {
    const b = (e.target as Element).closest("button");
    if (!b) return;
    if (b.dataset.hp === "tab") {
      const spread = Number(b.dataset.spread);
      pager.jump(pager.one() ? spread * 2 : spread);
    } else pager.go(b.dataset.hp === "next" ? 1 : -1);
  });

  bag.listen(window, "keydown", (e) => {
    if ((e.target as Element).closest?.("input,textarea,summary") || e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    // Only while the book is the thing on screen: further down, the arrows are the page's own.
    if (book.getBoundingClientRect().bottom < 200) return;
    if (!pager.one() && window.scrollY > bookEnd(pager.viewport()) + 2) return;
    e.preventDefault();
    pager.go(e.key === "ArrowRight" ? 1 : -1);
  });

  bag.listen(window, "scroll", pager.followScroll, { passive: true });

  const gesture = newGesture();
  let aim: Aim | null = null;
  // Anything else that moves the page (a key, a click, a link) ends the handler's own heading.
  const drop = () => { aim = null; };
  for (const type of ["keydown", "pointerdown", "hashchange"] as const) bag.listen(window, type, drop);

  const sections = () => sectionRanges(
    [part(root, "real"), part(root, "after")].map((el) => Math.round(el.getBoundingClientRect().top + window.scrollY)),
    document.documentElement.scrollHeight - window.innerHeight, window.innerHeight);

  bag.listen(window, "wheel", (e) => {
    if (pager.one() || e.ctrlKey || !e.deltaY || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    const vh = pager.viewport(), delta = e.deltaY * (e.deltaMode === 1 ? 40 : e.deltaMode === 2 ? vh : 1);
    const dir = Math.sign(delta), now = e.timeStamp;
    const fresh = readWheel(gesture, delta, e.deltaMode, now);
    const hold = () => { if (e.cancelable) e.preventDefault(); };
    if (gesture.held) { hold(); return; }
    const y = positionFor(aim, now, window.scrollY);
    const action = wheelAction({
      fresh, dir, y, goal: pager.goal(), firstRest: restY(0, vh), bookEnd: bookEnd(vh), sections, mapped: options.mapped(),
    });
    switch (action.kind) {
      case "turn":
        hold();
        gesture.held = true;
        aim = null;
        pager.jump(pager.goal() + action.by);
        break;
      case "glide":
        hold();
        gesture.held = true;
        aim = { from: window.scrollY, to: action.to, until: now + 900 };
        window.scrollTo({ top: action.to, behavior: smooth });
        break;
      case "edge": {
        // Where there is an edge ahead (the story's end, the limits of a tall section) the handler does the
        // scrolling, so one gesture stops there: a browser may not let a running native scroll be cancelled.
        hold();
        const to = dir > 0 ? Math.min(action.edge, y + delta) : Math.max(action.edge, y + delta);
        if (to === action.edge) gesture.held = true;
        aim = { from: window.scrollY, to, until: now + 250 };
        window.scrollTo({ top: to, behavior: Math.abs(delta) >= 50 ? smooth : "instant" });
        break;
      }
      default:
        aim = { from: window.scrollY, to: Math.max(0, y + delta), until: now + 250 };
    }
  }, { passive: false });

  // A swipe (the page follows the finger on phones), or a tap on the outer edge or corner.
  let drag: { id: number; dir: number; x: number; y: number; base: number; edge: boolean; moved: boolean } | null = null;
  bag.listen(book, "pointerdown", (e) => {
    if (e.button || (e.target as Element).closest(OWN_CLICKS)) return;
    const x = e.clientX - book.getBoundingClientRect().left, width = pager.pageWidth(), one = pager.one();
    if (e.pointerType === "mouse") e.preventDefault();
    drag = {
      id: e.pointerId, dir: x > (one ? width * 0.3 : width) ? 1 : -1, x: e.clientX, y: e.clientY,
      base: pager.grab(), edge: one || x < width * 0.2 || x > width * 1.8, moved: false,
    };
  });
  bag.listen(book, "pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved) {
      if (Math.abs(dx) < 8 || Math.abs(dy) > Math.abs(dx) * 1.6) return;
      drag.moved = true;
      book.setPointerCapture(e.pointerId);
    }
    pager.drag(clamp(drag.base - dx / pager.pageWidth(), Math.max(0, drag.base - 1), Math.min(pager.count() - 1, drag.base + 1)));
  });
  const up = (e: PointerEvent) => {
    if (!drag || e.pointerId !== drag.id) return;
    const d = drag;
    drag = null;
    if (d.moved) { pager.release(dragTarget(pager.offset(d.base), d.base)); return; }
    pager.release(null);
    if (e.type === "pointerup" && d.edge && Math.abs(e.clientY - d.y) < 8) pager.go(d.dir);
  };
  bag.listen(book, "pointerup", up);
  bag.listen(book, "pointercancel", up);
}

// The "scroll to see the features" hint: for the first few seconds at the top of the page, gone at once when the
// reader does anything.
export function bindCue(root: HTMLElement, bag: Bag) {
  const [cue] = parts(root, "cue");
  if (!cue) return;
  let timer = 0;
  const off = () => { bag.clear(timer); cue.classList.remove("is-on"); };
  timer = bag.timeout(() => {
    if (window.scrollY > 4) return;
    cue.classList.add("is-on");
    timer = bag.timeout(off, 6000);
  }, 900);
  for (const type of ["wheel", "scroll", "keydown"] as const) bag.listen(window, type, off, { passive: true, once: true });
  bag.add(() => cue.classList.remove("is-on"));
}
