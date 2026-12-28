import "./loading.css";
import { useEffect, useState } from "react";
import { LOADING } from "../messages";
import { LoreMark } from "./LoreMark";

/** How long before it admits that this is slow. */
export const SLOW_MS = 10_000;

// The app opens in steps (its code, its settings, the library), each drawing its own `Loading`: one that takes over from
// another carries its animation on instead of starting again.
const HANDOVER_MS = 500;
let began = 0, shown = 0, lastShown = -Infinity;
function animationStart(): number {
  const now = performance.now();
  if (!shown && now - lastShown > HANDOVER_MS) began = now;
  return Math.round(began - now);
}

/** Something big is loading: the LORE mark, its graph drawing itself out of the book, over what is being opened.
 *  `screen` centres it in the window (the app itself opening); otherwise it is centred in its container. */
export function Loading({ label, screen = false }: { label: string; screen?: boolean }) {
  const [slow, setSlow] = useState(false);
  const [start] = useState(animationStart);
  useEffect(() => { shown++; return () => { shown--; lastShown = performance.now(); }; }, []);
  useEffect(() => {
    const t = window.setTimeout(() => setSlow(true), SLOW_MS);
    return () => window.clearTimeout(t);
  }, []);
  return (
    <div className={`loading${screen ? " screen" : ""}`} role="status" style={{ ["--start" as string]: `${start}ms` }}>
      <LoreMark />
      <p>{label}</p>
      {slow && <p className="hint">{LOADING.slow}</p>}
    </div>
  );
}
