// The scope menu (world, books, reading progress) can be asked for from anywhere: it lives in the top bar, which in Read
// may be hidden, so the bar listens too (useChrome).
import { useEffect } from "react";

const EVENT = "lore-open-scope";

/** Opens the scope menu at the reading progress. */
export const openProgress = () => window.dispatchEvent(new Event(EVENT));

export function useProgressRequests(onRequest: () => void): void {
  useEffect(() => {
    window.addEventListener(EVENT, onRequest);
    return () => window.removeEventListener(EVENT, onRequest);
  }, [onRequest]);
}
