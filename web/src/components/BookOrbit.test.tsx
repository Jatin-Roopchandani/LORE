import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AddBookDialog } from "./AddBookDialog";
import { CLASSICS, OPDS, UPLOAD } from "../messages";
import { typeInto } from "../testUtils";

const worlds = [{ id: 1, name: "Alpha Saga", books: [] }];
const book = { id: "urn:book:1", title: "The Orbit", authors: ["An Author"], kind: "book" as const,
  href: "https://books.test/api/v1/opds/download/1.epub",
  download: "https://books.test/api/v1/opds/download/1.epub" };
const added = { book_id: "bk1", title: book.title, world: { id: 9, name: "The Orbit" }, filename: "The_Orbit.epub",
  processing: { state: "queued", job: 3 } };

type Reply = { status?: number; body: unknown };
let routes: Record<string, (url: string, init?: RequestInit) => Reply>;
const calls: { url: string; init?: RequestInit }[] = [];
beforeEach(() => {
  calls.length = 0;
  routes = {
    "/api/classics": () => ({ status: 404, body: { error: { code: "not_found", message: "" } } }),
    "/api/opds": () => ({ body: { enabled: true } }),
    "/api/opds/list": () => ({ body: { title: "BookOrbit", entries: [book], next: null } }),
    "/api/opds/add": () => ({ status: 202, body: added }),
  };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    const path = url.split("?")[0];
    const r = routes[path]?.(url, init) ?? { status: 404, body: { error: { code: "not_found", message: "" } } };
    return new Response(JSON.stringify(r.body), { status: r.status ?? 200, headers: { "Content-Type": "application/json" } });
  }));
  document.cookie = "lore_csrf=tok123";
});
afterEach(() => { vi.unstubAllGlobals(); });

const open = async () => {
  const props = { onClose: vi.fn(), onUploaded: vi.fn(), onOpenBook: vi.fn() };
  render(<AddBookDialog open worlds={worlds} {...props} />);
  await screen.findByRole("tab", { name: OPDS.tab });
  return props;
};

test("the BookOrbit tab stays hidden when the server is unconfigured", async () => {
  routes["/api/opds"] = () => ({ body: { enabled: false } });
  render(<AddBookDialog open worlds={worlds} onClose={vi.fn()} />);
  await waitFor(() => expect(calls.some((c) => c.url === "/api/opds")).toBe(true));
  expect(screen.queryByRole("tab", { name: OPDS.tab })).toBeNull();
  expect(screen.getByRole("button", { name: /EPUB veya PDF dosyasını buraya bırak/ })).toBeInTheDocument();
});

test("the BookOrbit tab lists a book and imports it in one click", async () => {
  const props = await open();
  await userEvent.click(screen.getByRole("tab", { name: OPDS.tab }));
  expect(await screen.findByText(book.title)).toBeInTheDocument();
  expect(screen.getByText("An Author")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: OPDS.addLabel(book.title) }));
  await waitFor(() => expect(props.onUploaded).toHaveBeenCalled());
  const add = calls.find((c) => c.url === "/api/opds/add");
  expect(add?.init?.method).toBe("POST");
  expect(JSON.parse(String(add?.init?.body))).toEqual({ href: book.download, world: "The Orbit" });
});

test("search asks the OPDS list and an empty result is shown", async () => {
  await open();
  await userEvent.click(screen.getByRole("tab", { name: OPDS.tab }));
  routes["/api/opds/list"] = (url) => url.includes("q=zzz")
    ? { body: { title: "BookOrbit", entries: [], next: null } }
    : { body: { title: "BookOrbit", entries: [book], next: null } };
  typeInto(screen.getByRole("searchbox", { name: OPDS.searchLabel }), "zzz");
  expect(await screen.findByText(OPDS.noResults)).toBeInTheDocument();
});

test("a list error is shown in Turkish", async () => {
  await open();
  routes["/api/opds/list"] = () => ({ status: 502, body: { error: { code: "opds_unavailable", message: "" } } });
  await userEvent.click(screen.getByRole("tab", { name: OPDS.tab }));
  expect(await screen.findByText(OPDS.failed)).toBeInTheDocument();
});

test("file upload stays available beside the BookOrbit tab", async () => {
  await open();
  await userEvent.click(screen.getByRole("tab", { name: CLASSICS.tabFile }));
  expect(screen.getByRole("button", { name: /EPUB veya PDF dosyasını buraya bırak/ })).toBeInTheDocument();
  expect(screen.getByText(UPLOAD.limits)).toBeInTheDocument();
});
