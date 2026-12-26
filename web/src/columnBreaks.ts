// Pages puts each chapter on a page of its own with `break-before: column`, which Firefox doesn't have. There, a
// `.col-fill` stands before everything that starts a page, and is made as tall as what is left of the column.
export const NO_COLUMN_BREAK = typeof CSS !== "undefined" && typeof CSS.supports === "function" && !CSS.supports("break-before", "column");

/** Sizes every `.col-fill` in a column text, first to last (each one moves all that follows it). */
export function fillColumns(content: HTMLElement): void {
  const fills = Array.from(content.querySelectorAll<HTMLElement>(".col-fill"));
  for (const f of fills) f.style.height = "0";
  const { top, height } = content.getBoundingClientRect();
  for (const f of fills) {
    f.style.height = "1px";                      // an empty block has no place of its own to measure
    const used = f.getBoundingClientRect().top - top;
    // At the top of a column already: nothing to fill. Half a pixel short, so rounding never spills into the next one.
    f.style.height = used < 0.5 ? "0" : `${Math.max(0, height - used - 0.5)}px`;
  }
}
