import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ActionMenu } from "./ActionMenu";

// A panel that scrolls, from 20 to 260, and a 210px menu starting where `menuLeft` says.
async function openAt(menuLeft: number) {
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const left = this.getAttribute("role") === "menu" ? menuLeft : 20;
    return { left, right: left + 210 } as DOMRect;
  });
  vi.spyOn(Element.prototype, "clientWidth", "get").mockImplementation(function (this: Element) { return this === document.documentElement ? 1000 : 240; });
  render(<div style={{ overflowX: "auto" }}><ActionMenu label="Daha fazla" items={[{ id: "a", label: "Yeniden adlandır", onSelect: () => {} }]} /></div>);
  await userEvent.click(screen.getByRole("button", { name: "Daha fazla" }));
  return screen.getByRole("menu").style.translate;
}
afterEach(() => vi.restoreAllMocks());

test("a menu its panel would cut off on the left moves in", async () => { expect(await openAt(-5)).toBe("29px"); });
test("a menu its panel would cut off on the right moves in", async () => { expect(await openAt(100)).toBe("-54px"); });
test("a menu that fits stays where it is", async () => { expect(await openAt(30)).toBe("0px"); });
