// Watches books being set up, wherever the reader is: polls while any is, and calls `onReady` once each is done.
import { useCallback, useEffect, useRef } from "react";
import { refreshBookStatus } from "./bookStatus";
import type { LibraryBook, LibraryStatus } from "./types";

export const WATCH_MS = 5000;
/** A paused book the server resumes by itself is looked at less often. */
export const PAUSED_MS = 60_000;
export const isWorking = (b: LibraryBook) => Boolean(b.processing) || b.job?.state === "running";

/** `paused`: something else is polling (the Library). Returns a way to say a book was just started. */
export function useProcessingWatch(status: LibraryStatus | null | undefined, paused: boolean, onReady: (book: LibraryBook) => void) {
  const watched = useRef(new Set<string>());
  const ready = useRef(onReady);
  ready.current = onReady;
  useEffect(() => {
    for (const b of status?.books ?? []) {
      if (isWorking(b)) watched.current.add(b.id);
      else if (watched.current.has(b.id) && (b.status === "graphed" || b.job?.state === "done")) {
        watched.current.delete(b.id);
        ready.current(b);
      }
    }
  }, [status]);
  const working = Boolean(status?.books.some(isWorking));
  const waiting = Boolean(status?.books.some((b) => b.job?.state === "waiting_quota" || b.job?.state === "waiting_window"));
  useEffect(() => {
    if (!(working || waiting) || paused) return;
    const t = setInterval(() => void refreshBookStatus(), working ? WATCH_MS : PAUSED_MS);
    return () => clearInterval(t);
  }, [working, waiting, paused]);
  return useCallback((bookId: string) => { watched.current.add(bookId); void refreshBookStatus(); }, []);
}
