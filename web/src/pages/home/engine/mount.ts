// Brings the homepage's book to life over its static markup, and returns how to stop it.
import { createBag, part, parts } from "./dom";
import { NARROW, REDUCED_MOTION } from "./media";
import { bindCue, bindInput } from "./input";
import { createPager, Pager } from "./pager";
import { liftedAt } from "./scrollMath";
import { createSky } from "./sky";
import { createStoryGraph } from "./storyGraph";
import { LIFT_ORDER } from "../graphData";


export function mountHome(root: HTMLElement): () => void {
  if (typeof window.matchMedia !== "function") return () => {};
  const bag = createBag();
  const narrow = window.matchMedia(NARROW), reduced = window.matchMedia(REDUCED_MOTION).matches;
  const phone = () => narrow.matches;
  root.classList.add("is-live");
  bag.add(() => root.classList.remove("is-live"));

  // The pen's strokes follow one another.
  for (const ink of parts(root, "ink")) {
    ink.querySelectorAll("path").forEach((p, i) => p.style.setProperty("--d", `${Number(ink.dataset.delay) + i * 0.55}s`));
  }

  let pager: Pager | undefined;
  const sky = createSky(part<HTMLCanvasElement>(root, "sky"), bag,
    { reduced, busy: () => part(root, "book").classList.contains("is-turning") });
  const graph = createStoryGraph(root, bag, { phone, reduced, turned: () => (pager?.shown() ?? 0) > 0.02, lit: sky.pulse });
  pager = createPager(root, bag, {
    phone, reduced,
    turning: graph.clearFlights,
    // The story's names lift with the first stretch of scroll, while its spread is flat.
    flat: (shown) => {
      if (reduced || shown > 0.02 || !pager) return;
      graph.lift(liftedAt(window.scrollY, pager.viewport(), LIFT_ORDER.length));
    },
    fitted: graph.layout,
  });
  bindInput(root, bag, pager, { reduced, mapped: graph.mapped });
  bindCue(root, bag);

  const book = pager;
  book.fit();
  if (!book.one()) book.kick();
  let queued = false;
  const refit = () => {
    if (queued) return;
    queued = true;
    bag.frame(() => { queued = false; book.fit(); });
  };
  bag.listen(window, "resize", refit);
  if (narrow.addEventListener) {
    narrow.addEventListener("change", refit);
    bag.add(() => narrow.removeEventListener("change", refit));
  }
  void document.fonts?.ready.then(() => { if (!bag.disposed) book.fit(); });
  // A phone has no scroll runway, so the page maps itself once.
  if (book.one() && !reduced) {
    bag.timeout(() => { if (book.goal() === 0 && graph.untouched()) graph.mapAll(); }, 1600);
  }
  return bag.dispose;
}
