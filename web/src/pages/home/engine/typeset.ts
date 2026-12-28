// Each spread gets the largest type that fits it.
import { parts } from "./dom";

const DECORATION = ".hp-note,.hp-sticky,.hp-coffee,.hp-ink,.hp-shade,.hp-askpop";

// Anything that no longer fits its page at this type size?
function overflows(page: HTMLElement): boolean {
  const bottom = page.clientHeight - parseFloat(getComputedStyle(page).paddingBottom) + 2;
  for (const child of page.children as HTMLCollectionOf<HTMLElement>) {
    if (!child.matches(DECORATION) && child.offsetTop + child.offsetHeight > bottom) return true;
  }
  for (const box of page.querySelectorAll<HTMLElement>(".hp-story,.hp-chat,.hp-fill.is-stack,.hp-code")) {
    if (box.scrollHeight > box.clientHeight + 3) return true;
  }
  const prose = page.querySelector<HTMLElement>(".hp-prose");
  if (!prose) return false;
  const edge = prose.getBoundingClientRect().right;
  return prose.clientHeight < 120
    || parts(prose, "ask").some((s) => [...s.getClientRects()].some((r) => r.left > edge - 2));
}

export function typeset(pages: HTMLElement[], phone: boolean, width: number, height: number): void {
  const floor = phone ? 14 : 18;
  const top = phone ? Math.min(17, width / 23) : Math.max(floor, Math.min(width / 27, height / 33, 28));
  const per = phone ? 1 : 2;
  for (let i = 0; i < pages.length; i += per) {
    const spread = pages.slice(i, i + per);
    let size = top;
    const apply = () => spread.forEach((p) => { p.style.fontSize = `${size}px`; });
    spread.forEach((p) => p.classList.remove("is-tight"));
    apply();
    while (size > floor && spread.some(overflows)) { size = Math.max(floor, size - 0.5); apply(); }
    if (!spread.some(overflows)) continue;
    // Still too much: drop what a small page can do without, then let the type go a little smaller.
    spread.forEach((p) => { if (overflows(p)) p.classList.add("is-tight"); });
    while (size > floor - 3 && spread.some(overflows)) { size -= 0.5; apply(); }
  }
}
