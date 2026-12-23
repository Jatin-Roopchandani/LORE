// The wheel and trackpad: one gesture, one page, while the book is pinned; below it, one section at a time.
// Pure: it reads wheel events and says what to do; input.ts does it.
import { TURNS } from "./scrollMath";

export interface Gesture { time: number; start: number; dir: number; size: number; peak: number; floor: number; held: boolean }

export const newGesture = (): Gesture => ({ time: -1e9, start: 0, dir: 0, size: 0, peak: 0, floor: 0, held: false });

// A gesture is a run of events with no pause in it; a repeated mouse notch, a change of direction or a fresh push
// during a fading tail starts a new one. Updates `g`, and says whether this event started one.
export function readWheel(g: Gesture, delta: number, deltaMode: number, time: number): boolean {
  const size = Math.abs(delta), dir = Math.sign(delta), gap = time - g.time;
  const fresh = gap > 180 || (dir !== g.dir && size >= 4) || deltaMode === 1 || (gap >= 40 && size >= 50 && size === g.size)
    || (time - g.start > 200 && size >= 25 && g.floor < g.peak * 0.5 && size > g.floor * 2.5 && size > g.size);
  if (fresh) Object.assign(g, { start: time, peak: size, floor: size, dir, held: false });
  else if (size > g.peak) g.peak = g.floor = size;
  else g.floor = Math.min(g.floor, size);
  g.time = time;
  g.size = size;
  return fresh;
}

// Where the handler's own smooth scroll is heading, until it gets there.
export interface Aim { from: number; to: number; until: number }

// The position a wheel event should be judged from. The aim counts only while it is fresh AND the page is still on
// the way there: once the scrollbar, a key or a link has taken the page elsewhere, the page's own position counts,
// so nothing is snapped back.
export function positionFor(aim: Aim | null, now: number, scrollY: number): number {
  if (!aim || now >= aim.until) return scrollY;
  const onTheWay = scrollY >= Math.min(aim.from, aim.to) - 2 && scrollY <= Math.max(aim.from, aim.to) + 2;
  return onTheWay ? aim.to : scrollY;
}

// Where each section below the book starts, and the furthest one can be scrolled inside it (a section taller than
// the window scrolls freely; a shorter one is a single stop).
export type Section = [start: number, end: number];

export function sectionRanges(starts: number[], maxScroll: number, vh: number): Section[] {
  return starts.map((a, i) => {
    const start = Math.min(a, maxScroll);
    const end = i < starts.length - 1 ? starts[i + 1] - vh : maxScroll;
    return [start, Math.max(start, end)];
  });
}

export type WheelAction =
  | { kind: "turn"; by: 1 | -1 }   // a whole page turn
  | { kind: "glide"; to: number }  // one smooth scroll to a section
  | { kind: "edge"; edge: number } // scroll by hand, stopping at this edge
  | { kind: "free" };              // the page scrolls as usual

export interface WheelState {
  fresh: boolean; dir: number; y: number;
  goal: number;      // the spread the book is heading for
  firstRest: number; bookEnd: number;
  sections: () => Section[];
  mapped: boolean;   // every name in the story is already on the map
}

export function wheelAction({ fresh, dir, y, goal, firstRest, bookEnd, sections, mapped }: WheelState): WheelAction {
  const free: WheelAction = { kind: "free" };
  if (y <= bookEnd + 2) {
    if (fresh && (dir > 0 ? goal < TURNS && (goal > 0 || mapped) : goal > 0)) return { kind: "turn", by: dir > 0 ? 1 : -1 };
    if (fresh && dir > 0 && goal === TURNS && y >= bookEnd - 2) return { kind: "glide", to: sections()[0][0] };
    // The first spread is paced by the scroll: the names lift as it goes, up to the first rest.
    if (dir > 0 && goal === 0 && y < firstRest - 2) return { kind: "edge", edge: firstRest };
    return free;
  }
  const s = sections();
  let i = s.length - 1;
  while (i >= 0 && y < s[i][0] - 2) i--;
  if (i < 0) return fresh ? { kind: "glide", to: dir > 0 ? s[0][0] : bookEnd } : free;
  const [start, end] = s[i];
  if (dir > 0) {
    if (y < end - 2) return { kind: "edge", edge: end };
    return fresh && s[i + 1] ? { kind: "glide", to: s[i + 1][0] } : free;
  }
  if (y <= start + 2) return fresh ? { kind: "glide", to: i ? s[i - 1][1] : bookEnd } : free;
  if (y > end + 2) return fresh ? { kind: "glide", to: end } : free;
  return { kind: "edge", edge: start };
}
