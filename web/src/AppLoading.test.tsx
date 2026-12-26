import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { resetBookStatus } from "./bookStatus";
import { LIBPAGE, LOADING, READER } from "./messages";

const { library, books, x } = vi.hoisted(() => ({ library: vi.fn(), books: vi.fn(),
  x: () => Promise.resolve({ error: { code: "x", message: "x" } }) }));
vi.mock("./api", async (importOriginal) => ({ ...(await importOriginal<typeof import("./api")>()),
  api: { library: () => library(), books: () => books(), worlds: () => Promise.resolve([]), settings: x, quota: x, mcp: x, overview: x, readingPosition: x } }));
vi.mock("./components/GraphCanvas", () => ({ GraphCanvas: () => null }));
vi.mock("./chatsApi", async (importOriginal) => ({ ...(await importOriginal<typeof import("./chatsApi")>()), chatsApi: { list: x } }));

const none = { books: [], note: null };
beforeEach(() => { localStorage.clear(); resetBookStatus(); library.mockReset(); books.mockReset(); });
const saysEmpty = () => screen.queryByText(READER.noBooks) ?? screen.queryByText(LIBPAGE.emptyTitle);

test("while the library is being read it says it is opening, never that it is empty", async () => {
  let read = (_: object) => {}, status = (_: object) => {};
  library.mockReturnValue(new Promise((r) => { read = r; }));
  books.mockReturnValue(new Promise((r) => { status = r; }));
  render(<App />);
  expect(screen.getByRole("status")).toHaveTextContent(LOADING.app);
  expect(saysEmpty()).toBeNull();
  await waitFor(() => expect(library).toHaveBeenCalled());
  expect(screen.getByRole("status")).toHaveTextContent(LOADING.app);
  await act(async () => read(none));
  expect(screen.getByRole("status")).toHaveTextContent(LOADING.app);
  expect(saysEmpty()).toBeNull();
  status({ books: [], gemini: { used_today: 0, limit: 1, answer_reserve: 0 } });
  expect(await screen.findByText(LIBPAGE.emptyTitle)).toBeInTheDocument();
  expect(screen.queryByText(LOADING.app)).toBeNull();
});

test("a status that can't be read doesn't hold the app up", async () => {
  library.mockResolvedValue(none);
  books.mockRejectedValue(new Error("down"));
  render(<App />);
  expect(await screen.findByText(READER.noBooks)).toBeInTheDocument();
});

test("a library that can't be read says so, with a way to try again", async () => {
  library.mockResolvedValueOnce({ error: { code: "unreachable", message: "" } }).mockResolvedValue(none);
  books.mockResolvedValue({ books: [], gemini: { used_today: 0, limit: 1, answer_reserve: 0 } });
  render(<App />);
  expect(await screen.findByRole("alert")).toHaveTextContent(/isn't reachable/);
  expect(saysEmpty()).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: READER.retry }));
  expect(await screen.findByText(LIBPAGE.emptyTitle)).toBeInTheDocument();
});
