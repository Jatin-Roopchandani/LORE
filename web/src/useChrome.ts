import { useCallback, useEffect, useLayoutEffect, useState } from "react";
import { useProgressRequests } from "./openScope";

/** How long the reader's bar stays up with nothing happening. */
export const IDLE_MS = 3000;
/** How long after the mouse leaves the bar it goes (long enough to cut a corner on the way back). */
export const LEAVE_MS = 400;

const test = (el: Element | null, selector: string) => { try { return !!el?.matches(selector); } catch { return false; } };
/** Whether a menu or popover opened from the bar (the book's contents, Aa, the scope, the navigation) is open. */
const popoverOpen = () => document.querySelector("header [aria-expanded='true']") !== null;

/** The reader's bar, the way an ebook app has it: hidden while reading, and up when asked for (a middle tap, the
 *  pointer at the top edge, a scroll up, keyboard focus). It goes away again on a page turn, a scroll down or a click
 *  in the text, and after `IDLE_MS` of nothing, unless the pointer is over it. While a popover is open it stays.
 *  It also goes once the mouse has been over it and leaves. `active` is whether the reader is on screen; `pinned`,
 *  whether there is nothing to read yet: the bar then stays, and is still up when the first book arrives. */
export function useChrome(active: boolean, pinned = false) {
  const [hidden, setHidden] = useState(true);
  const [touched, setTouched] = useState(0);
  const set = useCallback((h: boolean) => { if (!h || !popoverOpen()) setHidden(h); }, []);
  useProgressRequests(useCallback(() => setHidden(false), []));
  const reset = useCallback(() => setHidden(true), []);
  useLayoutEffect(() => (pinned ? () => setHidden(false) : undefined), [pinned]);
  useEffect(() => {
    if (!active || hidden || pinned) return;
    let over = false, timer = 0;
    const move = (e: PointerEvent) => {
      if (e.pointerType === "touch") return;
      const now = !!(e.target as Element | null)?.closest?.("header");
      if (now) window.clearTimeout(timer);
      else if (over) timer = window.setTimeout(() => set(true), LEAVE_MS);
      over = now;
    };
    document.addEventListener("pointerover", move);
    return () => { window.clearTimeout(timer); document.removeEventListener("pointerover", move); };
  }, [active, hidden, pinned, set]);
  useEffect(() => {
    if (!active || hidden || pinned) return;
    let timer = 0;
    const check = () => { timer = test(document.querySelector("header"), ":hover") || popoverOpen() ? window.setTimeout(check, 1000) : (setHidden(true), 0); };
    timer = window.setTimeout(check, IDLE_MS);
    return () => window.clearTimeout(timer);
  }, [active, hidden, pinned, touched]);
  useEffect(() => {
    if (!active) return;
    const inBar = (e: Event) => (e.target as Element | null)?.closest?.("header") ?? null;
    const focus = (e: FocusEvent) => { if (inBar(e) && test(e.target as Element, ":focus-visible")) setHidden(false); };
    const use = (e: Event) => { if (inBar(e)) setTouched((n) => n + 1); };   // using the bar keeps it up a while longer
    document.addEventListener("focusin", focus);
    document.addEventListener("pointerdown", use);
    document.addEventListener("keydown", use);
    return () => { document.removeEventListener("focusin", focus); document.removeEventListener("pointerdown", use); document.removeEventListener("keydown", use); };
  }, [active]);
  return { hidden: hidden && !pinned, setHidden: set, reset };
}
