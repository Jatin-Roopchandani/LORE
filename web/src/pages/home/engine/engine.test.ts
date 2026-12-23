import { bookEnd, bookSize, dragTarget, liftedAt, restY, spreadAt, turnMs, TURNS } from "./scrollMath";
import { newGesture, positionFor, readWheel, sectionRanges, wheelAction, WheelState } from "./wheel";

const VH = 1000;

describe("scroll position and spreads", () => {
  test("each spread has its rest point, and the last ends the runway", () => {
    expect([0, 1, 2, 3, 4].map((n) => restY(n, VH))).toEqual([600, 1500, 2400, 3300, 4200]);
    expect(bookEnd(VH)).toBe(restY(TURNS, VH));
    expect(restY(9, VH)).toBe(4200);
  });

  test("a position is the spread being headed for", () => {
    expect(spreadAt(0, VH, true)).toBe(0);
    expect(spreadAt(600, VH, true)).toBe(0);
    expect(spreadAt(700, VH, true)).toBe(1);
    expect(spreadAt(700, VH, false)).toBe(0);
    expect(spreadAt(2401, VH, true)).toBe(2);
    expect(spreadAt(9000, VH, true)).toBe(4);
  });

  test("the story's names lift over the first stretch", () => {
    expect(liftedAt(0, VH, 4)).toBe(0);
    expect(liftedAt(100, VH, 4)).toBe(1);
    expect(liftedAt(600, VH, 4)).toBe(4);
    expect(liftedAt(3000, VH, 4)).toBe(4);
  });

  test("turn length, and where a dragged page goes", () => {
    expect(turnMs(1)).toBe(500);
    expect(turnMs(0.1)).toBe(260);
    expect(turnMs(3)).toBe(600);
    expect(dragTarget(0.2, 2)).toBe(2);
    expect(dragTarget(0.3, 2)).toBe(3);
    expect(dragTarget(-0.3, 2)).toBe(1);
  });

  test("the book is sized for its desk", () => {
    const wide = bookSize(1280, 620, false);
    expect(wide.width).toBe(wide.page * 2);
    expect(wide.height).toBeLessThanOrEqual(586);
    expect(wide.margin).toBeGreaterThanOrEqual(88);
    expect(bookSize(390, 700, true)).toEqual({ width: 374, height: 632, page: 374, margin: 18 });
  });
});

describe("wheel gestures", () => {
  const read = (events: [delta: number, time: number][]) => {
    const g = newGesture();
    return events.map(([d, t]) => readWheel(g, d, 0, t));
  };

  test("a trackpad swipe and its fading tail are one gesture", () => {
    expect(read([[4, 0], [20, 16], [60, 32], [40, 48], [20, 64], [9, 80], [3, 96]])).toEqual([true, false, false, false, false, false, false]);
  });

  test("a pause, a repeated mouse notch, a turn back or a fresh push starts another", () => {
    expect(read([[100, 0], [100, 500]])).toEqual([true, true]);
    expect(read([[100, 0], [100, 60]])).toEqual([true, true]);
    expect(read([[100, 0], [-100, 16]])).toEqual([true, true]);
    expect(read([[60, 0], [50, 100], [40, 150], [10, 200], [3, 250], [40, 300]]).at(-1)).toBe(true);
  });
});

describe("what a wheel event does", () => {
  const sections = () => sectionRanges([4200 + VH, 4200 + 2500], 8000, VH);
  const at = (state: Partial<WheelState>) => wheelAction({
    fresh: true, dir: 1, y: 0, goal: 0, firstRest: 600, bookEnd: 4200, mapped: true, sections, ...state,
  });

  test("in the book, one gesture turns one page", () => {
    expect(at({ y: 600 })).toEqual({ kind: "turn", by: 1 });
    expect(at({ y: 2400, goal: 2, dir: -1 })).toEqual({ kind: "turn", by: -1 });
    expect(at({ y: 2400, goal: 2, fresh: false })).toEqual({ kind: "free" });
  });

  test("the first spread is paced by the scroll until its names are on the map", () => {
    expect(at({ mapped: false })).toEqual({ kind: "edge", edge: 600 });
  });

  test("past the last spread, one section at a time", () => {
    expect(sections()).toEqual([[5200, 5700], [6700, 8000]]);
    expect(at({ y: 4200, goal: 4 })).toEqual({ kind: "glide", to: 5200 });
    expect(at({ y: 5200 })).toEqual({ kind: "edge", edge: 5700 });
    expect(at({ y: 5700 })).toEqual({ kind: "glide", to: 6700 });
    expect(at({ y: 6700, dir: -1 })).toEqual({ kind: "glide", to: 5700 });
    expect(at({ y: 5200, dir: -1 })).toEqual({ kind: "glide", to: 4200 });
    expect(at({ y: 8000 })).toEqual({ kind: "free" });
  });

  test("the handler's own heading is forgotten once the page has gone elsewhere", () => {
    const aim = { from: 1000, to: 2000, until: 500 };
    expect(positionFor(aim, 100, 1500)).toBe(2000);
    expect(positionFor(aim, 100, 6000)).toBe(6000); // the scrollbar, a key or a link
    expect(positionFor(aim, 100, 0)).toBe(0);
    expect(positionFor(aim, 600, 1500)).toBe(1500);
    expect(positionFor(null, 0, 42)).toBe(42);
  });
});
