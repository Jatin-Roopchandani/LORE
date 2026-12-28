import { act, render, screen } from "@testing-library/react";
import { LOADING } from "../messages";
import { Loading, SLOW_MS } from "./Loading";

test("it says what is opening, and owns up when that is slow", () => {
  vi.useFakeTimers();
  render(<Loading label={LOADING.app} />);
  expect(screen.getByRole("status")).toHaveTextContent(LOADING.app);
  expect(screen.queryByText(LOADING.slow)).toBeNull();
  act(() => { vi.advanceTimersByTime(SLOW_MS); });
  expect(screen.getByText(LOADING.slow)).toBeInTheDocument();
  vi.useRealTimers();
});
