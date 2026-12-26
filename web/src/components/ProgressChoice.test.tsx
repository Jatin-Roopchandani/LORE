import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { api } from "../api";
import { POSITION } from "../messages";
import { undecided } from "../progress";
import { savePlace } from "../readerStore";
import type { PositionBook, ReadingPositionData } from "../types";
import { ProgressChoice } from "./ProgressChoice";

vi.mock("../api", () => ({ api: { setReadingPosition: vi.fn() }, isError: (x: object) => "error" in x }));
const set = vi.mocked(api.setReadingPosition);
beforeEach(() => { localStorage.clear(); set.mockReset().mockResolvedValue({} as ReadingPositionData); });

// Sections 3 to 5 are chapters 1 to 3; 1 and 2 come before the story.
const book = (id: string, over: Partial<PositionBook> = {}): PositionBook => ({ id, title: id.toUpperCase(), series: null, series_index: null, chapters: 3,
  order: "unknown", state: "finished", progress_chapter: 0, sections: [3, 4, 5].map((seq, i) => ({ seq, number: i + 1, heading: null })), ...over });
const ask = (...ids: string[]) => {
  const onDone = vi.fn();
  render(<ProgressChoice books={ids.map((id) => ({ world: "7", book: book(id) }))} onDone={onDone} />);
  return onDone;
};
const sent = () => set.mock.calls.map(([world, body]) => [world, body.change]);
const press = (name: string) => userEvent.click(screen.getByRole("button", { name: new RegExp(name) }));

test("only books on show whose reader has said nothing are asked about", () => {
  const list = { world: { id: 7, name: "W" }, books: [book("a"), book("b", { marked_finished: true }), book("c", { state: "reading" }), book("d")] } as ReadingPositionData;
  expect(undecided([list], new Set(["a", "b", "c"])).map((u) => u.book.id)).toEqual(["a"]);
});

test("only what I've read: up to the chapter the book was left in here", async () => {
  savePlace("a", { seq: 4, scroll: 0.5 });
  const onDone = ask("a");
  expect(screen.getByText(POSITION.askReadHint(2))).toBeInTheDocument();
  await press(POSITION.askRead);
  await waitFor(() => expect(onDone).toHaveBeenCalled());
  expect(sent()).toEqual([["7", { book_id: "a", state: "reading", chapter: 4 }]]);
});

test("a lone book never opened, or left before its story, starts at chapter 1", async () => {
  savePlace("a", { seq: 1, scroll: 0 });
  ask("a");
  await press(POSITION.askRead);
  expect(sent()).toEqual([["7", { book_id: "a", state: "reading", chapter: 3 }]]);
});

test("of several, the ones never opened here aren't started, and the ones being read are sent last", async () => {
  savePlace("a", { seq: 5, scroll: 0 });
  ask("a", "b");
  await press(POSITION.askRead);
  await waitFor(() => expect(sent()).toEqual([["7", { book_id: "b", state: "not_started" }], ["7", { book_id: "a", state: "reading", chapter: 5 }]]));
});

test("the whole book marks it finished; a refused change says so and stays", async () => {
  set.mockResolvedValueOnce({ error: { code: "x", message: "" } } as never);
  const onDone = ask("a");
  await press(POSITION.askAll);
  expect(await screen.findByRole("alert")).toHaveTextContent(POSITION.failed);
  expect(onDone).not.toHaveBeenCalled();
  await press(POSITION.askAll);
  await waitFor(() => expect(onDone).toHaveBeenCalled());
  expect(sent()[1]).toEqual(["7", { book_id: "a", state: "finished" }]);
});
