import { act, renderHook } from "@testing-library/react";
import { IDLE_MS, LEAVE_MS, useChrome } from "./useChrome";

let header: HTMLElement;
beforeEach(() => {
  vi.useFakeTimers();
  document.body.innerHTML = '<header><button id="aa" aria-expanded="false">Aa</button></header>';
  header = document.querySelector("header")!;
});
afterEach(() => { vi.useRealTimers(); document.body.innerHTML = ""; });

test("the bar starts hidden, shows when asked for, and hides on a page turn", () => {
  const { result } = renderHook(() => useChrome(true));
  expect(result.current.hidden).toBe(true);
  act(() => result.current.setHidden(false));   // a middle tap
  expect(result.current.hidden).toBe(false);
  act(() => result.current.setHidden(true));    // a page turn
  expect(result.current.hidden).toBe(true);
});

test("it hides itself after a few idle seconds, not while the pointer is over it, and using it holds it up longer", () => {
  const { result } = renderHook(() => useChrome(true));
  act(() => result.current.setHidden(false));
  act(() => { vi.advanceTimersByTime(IDLE_MS - 100); });
  expect(result.current.hidden).toBe(false);
  act(() => { header.dispatchEvent(new Event("pointerdown", { bubbles: true })); });
  act(() => { vi.advanceTimersByTime(IDLE_MS - 100); });
  expect(result.current.hidden).toBe(false);
  act(() => { vi.advanceTimersByTime(200); });
  expect(result.current.hidden).toBe(true);
});

test("an open popover keeps it up: nothing hides it until the popover closes", () => {
  const { result } = renderHook(() => useChrome(true));
  act(() => result.current.setHidden(false));
  document.getElementById("aa")!.setAttribute("aria-expanded", "true");
  act(() => result.current.setHidden(true));      // a page turn or a scroll
  expect(result.current.hidden).toBe(false);
  act(() => { vi.advanceTimersByTime(IDLE_MS * 3); });
  expect(result.current.hidden).toBe(false);
  document.getElementById("aa")!.setAttribute("aria-expanded", "false");
  act(() => { vi.advanceTimersByTime(IDLE_MS); });
  expect(result.current.hidden).toBe(true);
});

test("with nothing to read it stays; once a book is there it is still up, until the mouse leaves it", () => {
  const { result, rerender } = renderHook(({ pinned }) => useChrome(true, pinned), { initialProps: { pinned: true } });
  act(() => { result.current.setHidden(true); vi.advanceTimersByTime(IDLE_MS * 3); });
  expect(result.current.hidden).toBe(false);
  rerender({ pinned: false });
  expect(result.current.hidden).toBe(false);
  const over = (el: Element) => act(() => { el.dispatchEvent(new Event("pointerover", { bubbles: true })); });
  over(header);
  over(document.body);
  act(() => { vi.advanceTimersByTime(LEAVE_MS - 50); });
  expect(result.current.hidden).toBe(false);
  over(header);                                   // back in time: it stays
  act(() => { vi.advanceTimersByTime(LEAVE_MS); });
  expect(result.current.hidden).toBe(false);
  over(document.body);
  act(() => { vi.advanceTimersByTime(LEAVE_MS); });
  expect(result.current.hidden).toBe(true);
});
