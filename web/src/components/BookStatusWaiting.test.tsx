import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BookStatus } from "./BookStatus";
import { processingLine } from "../bookStatus";
import { PROCESSING } from "../messages";
import type { LibraryBook } from "../types";

const waiting = (resumable_at: string): LibraryBook => ({
  id: "b1", title: "Dracula", author: null, status: "chunked", world: "Dracula",
  series: null, series_index: null, processing: true,
  job: { stage: "extract", state: "waiting_window", done: 0, total: 10, stopped_reason: null,
    resumable_at, can_continue: false, continue_reason: "", auto_resume: true, plan: null },
});

test("a book waiting for the nightly window says when it starts and offers Şimdi başlat", async () => {
  const onGo = vi.fn();
  const onStartNow = vi.fn();
  const at = "2026-12-31T00:05:00+00:00";
  const clock = new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  render(<BookStatus book={waiting(at)} now={Date.parse("2026-12-31T12:00:00+00:00")}
    busy={false} onGo={onGo} onStartNow={onStartNow} />);
  expect(screen.getByText(new RegExp(`Gece ${clock}'te başlayacak`))).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Şimdi başlat: Dracula" })).toBeEnabled();
  await userEvent.click(screen.getByRole("button", { name: "Şimdi başlat: Dracula" }));
  expect(onStartNow).toHaveBeenCalledTimes(1);
  expect(onGo).not.toHaveBeenCalled();
});

test("the chat's processing line says the same in Turkish", () => {
  const at = "2026-12-31T00:05:00+00:00";
  const clock = new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  const b = waiting(at);
  const line = processingLine({
    book_id: "b1", title: "Dracula", stage: "extract", done: 0, total: 10,
    state: "waiting_window", resumable_at: b.job!.resumable_at,
  }, Date.parse("2026-12-31T12:00:00+00:00"));
  expect(line).toContain(PROCESSING.waitingWindow(clock));
});
