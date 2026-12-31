import { useEffect, useState } from "react";
import { api, isError } from "./api";
import { LIBRARY, PROCESSING } from "./messages";
import type { LibraryBook, LibraryStatus, ProcessingBook, World } from "./types";
import { ALL_WORLDS } from "./worlds";
import { isUnstarted } from "./offer";

// The Library's book status (GET /api/books), shared: the Library publishes every poll it makes, so the ask box's
// "still being processed" note follows it without polling of its own. `useBookStatus` reads it once on mount and
// whenever `refreshKey` changes (an answer finished, the library changed), and then takes whatever is published.
let latest: LibraryStatus | null = null;
const listeners = new Set<(s: LibraryStatus) => void>();

export function subscribeBookStatus(listener: (s: LibraryStatus) => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function publishBookStatus(status: LibraryStatus): void {
  latest = status;
  listeners.forEach((f) => f(status));
}

/** Reads the books' status and tells everyone who follows it. A hint only: a failed read changes nothing. */
export async function refreshBookStatus(): Promise<void> {
  try {
    const r = await api.books();
    if (r && !isError(r) && Array.isArray(r.books)) publishBookStatus(r);
  } catch { /* the next read may work */ }
}

/** undefined until it has been read; null when it couldn't be. */
export function useBookStatus(refreshKey: string | number = 0): LibraryStatus | null | undefined {
  const [status, setStatus] = useState<LibraryStatus | null | undefined>(latest ?? undefined);
  useEffect(() => subscribeBookStatus(setStatus), []);
  useEffect(() => {
    let live = true;
    // A hint only: a failed read (or an older server) just shows no note, and keeps what was known.
    const unread = () => { if (live) setStatus((s) => s ?? null); };
    Promise.resolve().then(() => api.books())
      .then((r) => { if (r && !isError(r) && Array.isArray(r.books)) { if (live) publishBookStatus(r); } else unread(); })
      .catch(unread);
    return () => { live = false; };
  }, [refreshKey]);
  return status;
}

// Only for tests: forget what was published.
export function resetBookStatus(): void { latest = null; }

/** The books in `world` (a world id, or "all") still being set up, so not searched yet. One never started is offered
 *  set-up instead (components/ProcessOffer). */
export function unprocessedBooks(status: LibraryStatus | null | undefined, world: string, worlds: World[] | null): LibraryBook[] {
  if (!status) return [];
  const inWorld = world === ALL_WORLDS ? null
    : new Set((worlds ?? []).find((w) => String(w.id) === world)?.books.map((b) => b.id) ?? []);
  return status.books.filter((b) => b.status !== "graphed" && b.job?.state !== "done" && !isUnstarted(b)
    && (inWorld === null || inWorld.has(b.id)));
}

const clock = (d: Date) => d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });

function progress(stage: string | null, done: number | null, total: number | null): string | null {
  if (stage === null || done === null || total === null) return null;
  if (stage === "extract") return total > 0 ? PROCESSING.partsRead(done, total) : LIBRARY.stage(stage).toLowerCase();
  const label = LIBRARY.stage(stage).toLowerCase();
  return total > 1 ? PROCESSING.stageCount(label, done, total) : label;
}

function when(b: ProcessingBook, now: number): string {
  if (b.state === "running") return PROCESSING.running;
  if (b.state === "waiting_window" && b.resumable_at) {
    return PROCESSING.waitingWindow(clock(new Date(b.resumable_at)));
  }
  if (b.state === "waiting_quota" && b.resumable_at) {
    const at = new Date(b.resumable_at);
    const left = Math.ceil((at.getTime() - now) / 60000);
    return left > 0 ? PROCESSING.resumesAfter(clock(at), LIBRARY.inHM(left)) : PROCESSING.resumingSoon;
  }
  if (b.state === "waiting_key") return PROCESSING.pausedKey;
  if (b.state === "failed") return PROCESSING.failed;
  return PROCESSING.paused;
}

/** A book of the Library as an answer names it, for `processingLine`. */
export const asProcessing = (b: LibraryBook): ProcessingBook => ({
  book_id: b.id, title: b.title, stage: b.job?.stage ?? null, done: b.job?.done ?? null, total: b.job?.total ?? null,
  state: b.processing ? "running" : b.job?.state ?? "not_started", resumable_at: b.job?.resumable_at ?? null });

/** What the chat says of one book an empty answer could not search: the text after its title. `left`: how long a
 *  running one still needs, when that is known. */
export function processingLine(b: ProcessingBook, now: number, left: string | null = null): string {
  if (b.state === "not_started") return PROCESSING.notStarted;
  return `${PROCESSING.stillBeing(progress(b.stage, b.done, b.total))} ${b.state === "running" && left ? PROCESSING.timeLeft(left) : when(b, now)}`;
}

/** The ask box's count for a book: "969/1,051", or null with nothing counted yet. */
export function askCount(b: LibraryBook): string | null {
  return b.job && b.job.total > 0 ? PROCESSING.askCount(b.job.done, b.job.total) : null;
}
