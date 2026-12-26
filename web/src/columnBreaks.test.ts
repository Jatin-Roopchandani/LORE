import { fillColumns } from "./columnBreaks";

// A column 100px tall, and blocks stacked down it: whatever doesn't fit in what is left goes to the next column's top.
function column(...blocks: (number | "fill")[]) {
  const content = document.createElement("div");
  const kids = blocks.map((b) => { const el = document.createElement("div"); if (b === "fill") el.className = "col-fill"; else el.style.height = `${b}px`; content.append(el); return el; });
  const topOf = (el: Element) => {
    let y = 0;
    for (const k of kids) { const h = parseFloat(k.style.height) || 0; if (y + h > 100) y = 0; if (k === el) return y; y += h; }
    return y;
  };
  content.getBoundingClientRect = () => ({ top: 0, height: 100 }) as DOMRect;
  for (const k of kids) k.getBoundingClientRect = () => ({ top: topOf(k) }) as DOMRect;
  fillColumns(content);
  return kids.map(topOf);
}

test("what follows a fill starts a column", () => {
  expect(column(40, "fill", 20, 30, "fill", 10)).toEqual([0, 40, 0, 20, 50, 0]);
});

test("a fill at the top of a column takes no room", () => {
  expect(column("fill", 20)).toEqual([0, 0]);
  expect(column(100, "fill", 20)[2]).toBe(0);
});

test("a blank page's 1px spacer is followed by a whole column", () => {
  expect(column(40, "fill", 1, "fill", 20)).toEqual([0, 40, 0, 1, 0]);
});
