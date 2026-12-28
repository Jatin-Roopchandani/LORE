// Where the book's spreads sit along the page's scroll, and how long a turn takes. Pure: no DOM.

// In viewport heights: the story's names lift over LIFT; after it each spread has a rest point SEG apart.
export const LIFT = 0.6, SEG = 0.9, TURNS = 4, TURN_MS = 500;

export const clamp = (v: number, min: number, max: number) => Math.min(max, Math.max(min, v));

export const restY = (spread: number, vh: number) => Math.round(vh * (LIFT + clamp(spread, 0, TURNS) * SEG));

// The pinned book's scroll runway ends at the last spread's rest point.
export const bookEnd = (vh: number) => restY(TURNS, vh);

// The spread for a scroll position reached by the scrollbar, keys or touch: the one being headed for.
export function spreadAt(y: number, vh: number, down: boolean): number {
  if (y <= restY(0, vh) + 2) return 0;
  for (let k = 1; k <= TURNS; k++) if (Math.abs(y - restY(k, vh)) <= 2) return k;
  return clamp(Math.floor((y / vh - LIFT) / SEG) + (down ? 1 : 0), 0, TURNS);
}

// How many of the story's names are lifted onto the map at this scroll position.
export const liftedAt = (y: number, vh: number, total: number) =>
  y <= vh * 0.03 ? 0 : Math.min(total, Math.ceil((y / restY(0, vh)) * total));

// A turn over `distance` spreads (part of one, when caught halfway).
export const turnMs = (distance: number) => (distance > 1.05 ? TURN_MS + 100 : Math.max(260, TURN_MS * distance));

export const easeOut = (k: number) => 1 - (1 - k) ** 3;

// Where a dragged page goes when let go: on past a quarter of the way, otherwise back.
export const dragTarget = (offset: number, base: number) => (Math.abs(offset) > 0.25 ? base + Math.sign(offset) : base);

export interface BookSize { width: number; height: number; page: number; margin: number }

// The book drawn at its real size for the desk it lies on. A phone shows one page; `margin` is the reader's.
export function bookSize(deskWidth: number, deskHeight: number, phone: boolean): BookSize {
  if (phone) {
    const page = deskWidth - 16;
    return { width: page, height: Math.max(440, deskHeight - 48 - 8 - 12), page, margin: 18 };
  }
  const room = Math.max(500, deskHeight - 34);
  const wide = Math.round(Math.min(deskWidth * 0.88, room * 1.78));
  const height = Math.round(Math.min(room, wide / 1.34));
  const page = wide / 2;
  return { width: wide, height, page, margin: Math.round(clamp(page * 0.15, 88, 150)) };
}
