import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { HOME, LEGAL, SITE } from "../../messages";
import Router from "../../Router";
import Legal from "../site/Legal";
import Home from "./Home";

// The pages' media queries: none match (a wide screen with motion), unless a test says otherwise.
function media(matching: string[] = []) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: matching.some((m) => query.includes(m)), media: query, addEventListener() {}, removeEventListener() {},
  }));
}

beforeEach(() => {
  media();
  vi.stubGlobal("scrollTo", vi.fn());
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.useRealTimers();
  document.head.querySelectorAll("meta").forEach((m) => m.remove());
});

function mark(name: string, content: string) {
  const meta = document.createElement("meta");
  meta.name = name;
  meta.content = content;
  document.head.append(meta);
}

const bar = () => screen.getByRole("navigation", { name: SITE.navLabel });

describe("the homepage", () => {
  test("is the book, the real app and the last call, with no FAQ", () => {
    render(<Home signedIn={false} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(HOME.story.headline);
    for (const name of [HOME.sealed.title, HOME.real.title, HOME.after.title]) {
      expect(screen.getByRole("heading", { level: 2, name, hidden: true })).toBeInTheDocument();
    }
    expect(document.title).toBe(HOME.title);
    const footer = screen.getByRole("contentinfo");
    expect(within(footer).getAllByRole("link").map((a) => a.getAttribute("href")))
      .toEqual(["/guide", "/self-hosting", "/blog", SITE.githubUrl, "/privacy", "/terms"]);
  });

  test("the top bar has the home link, GitHub with its stars, and one button to start", () => {
    render(<Home signedIn={false} />);
    expect(within(bar()).getByRole("link", { name: SITE.brandLabel })).toHaveAttribute("href", "/");
    expect(within(bar()).getByRole("link", { name: SITE.githubLabel("300") })).toHaveAttribute("href", SITE.githubUrl);
    expect(within(bar()).getByRole("link", { name: SITE.start + SITE.startMore })).toHaveAttribute("href", "/signin");
    expect(within(bar()).getAllByRole("link")).toHaveLength(3);
  });

  test("the server's star count is shown, and read out", () => {
    mark("lore-stars", "1287");
    render(<Home signedIn={false} />);
    expect(within(bar()).getByRole("link", { name: SITE.githubLabel("1.2k") })).toHaveTextContent("1.2k+");
  });

  test("a signed-in visitor gets Open LORE in place of every start button", () => {
    mark("lore-signed-in", "1");
    render(<Home />);
    expect(screen.queryAllByRole("link", { name: SITE.start + SITE.startMore, hidden: true })).toHaveLength(0);
    const open = screen.getAllByRole("link", { name: SITE.openLore, hidden: true });
    expect(open).toHaveLength(4); // the bar, the first and last pages, the last call
    for (const a of open) expect(a).toHaveAttribute("href", "/app");
  });

  test("a name in the story goes on the map and comes off again", () => {
    render(<Home signedIn={false} />);
    const holmes = screen.getByRole("button", { name: HOME.nameToggle(HOME.names.holmes.full) });
    expect(holmes).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(holmes);
    expect(holmes).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: HOME.story.mapPage }));
    expect(screen.getByRole("button", { name: HOME.story.startOver })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: HOME.story.startOver }));
    expect(holmes).toHaveAttribute("aria-pressed", "false"); // the lifted names go back, Holmes among them
  });

  test("asking about a line shows the question at once and its answer after a beat", () => {
    vi.useFakeTimers();
    const { container } = render(<Home signedIn={false} />);
    const line = container.querySelectorAll<HTMLElement>('[data-hp="ask"]')[0];
    fireEvent.keyDown(line, { key: "Enter" });
    const card = container.querySelector(".hp-answer.is-home")!;
    expect(card).toHaveTextContent(HOME.line.answers[0].q);
    expect(card).toHaveClass("is-wait");
    act(() => { vi.advanceTimersByTime(600); });
    expect(card).not.toHaveClass("is-wait");
    expect(card).toHaveTextContent(HOME.line.answers[0].src);
    expect(line).toHaveAttribute("aria-pressed", "true");
  });

  test("the screenshots' titles pick which one is shown", () => {
    const { container } = render(<Home signedIn={false} />);
    fireEvent.click(screen.getByRole("button", { name: HOME.real.limit.title, hidden: true }));
    expect(container.querySelector(".hp-feat.is-on")).toHaveClass("is-limit");
    expect(container.querySelectorAll(".hp-feat.is-on")).toHaveLength(1);
    for (const img of container.querySelectorAll("img")) {
      expect(img).toHaveAttribute("width");
      expect(img).toHaveAttribute("height");
      expect(img).toHaveAttribute("loading", "lazy");
    }
  });

  test("unmounting takes its window listeners and timers with it", () => {
    vi.useFakeTimers();
    const added = vi.spyOn(window, "addEventListener"), removed = vi.spyOn(window, "removeEventListener");
    const { unmount } = render(<Home signedIn={false} />);
    unmount();
    const types = (calls: unknown[][]) => calls.map((c) => c[0] as string).filter((t) => t !== "error").sort();
    expect(added.mock.calls.length).toBeGreaterThan(0);
    for (const [type, fn] of added.mock.calls) expect(removed.mock.calls).toContainEqual(expect.arrayContaining([type, fn]));
    expect(types(removed.mock.calls).length).toBeGreaterThanOrEqual(types(added.mock.calls).length);
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe("privacy and terms", () => {
  test("privacy says what is stored, where it goes, the cookies, deletion and whom to ask", () => {
    render(<Legal kind="privacy" signedIn={false} />);
    expect(screen.getByRole("heading", { level: 1, name: LEGAL.privacy.title })).toBeInTheDocument();
    for (const s of LEGAL.privacy.sections) expect(screen.getByRole("heading", { level: 2, name: s.h })).toBeInTheDocument();
    expect(screen.getByText(`${LEGAL.updatedLabel}`, { exact: false })).toHaveTextContent(LEGAL.updated);
    expect(screen.getByText(/30 days: your question/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: LEGAL.contact })).toHaveAttribute("href", `mailto:${LEGAL.contact}`);
    expect(document.title).toBe(LEGAL.privacy.docTitle);
    // The same top bar as the homepage; the footer keeps the FAQ here.
    expect(within(bar()).getByRole("link", { name: SITE.brandLabel })).toHaveAttribute("href", "/");
    expect(within(bar()).getByRole("link", { name: SITE.start + SITE.startMore })).toHaveAttribute("href", "/signin");
    const footer = screen.getByRole("contentinfo");
    expect(footer.querySelector('a[href="/faq"]')).not.toBeNull();
    expect(within(footer).getByRole("link", { name: SITE.terms })).toHaveAttribute("href", "/terms");
  });

  test("terms cover the beta, your books, your key, fair use and accounts", () => {
    render(<Legal kind="terms" signedIn />);
    expect(screen.getByRole("heading", { level: 1, name: LEGAL.terms.title })).toBeInTheDocument();
    for (const s of LEGAL.terms.sections) expect(screen.getByRole("heading", { level: 2, name: s.h })).toBeInTheDocument();
    expect(screen.getByText(/Upload only books you own, for your own personal use/)).toBeInTheDocument();
    expect(within(bar()).getByRole("link", { name: SITE.openLore })).toHaveAttribute("href", "/app");
    expect(document.title).toBe(LEGAL.terms.docTitle);
  });

  test("the router draws them in multi mode, from their own chunk", async () => {
    render(<Router pathname="/privacy" multi />);
    expect(await screen.findByRole("heading", { level: 1, name: LEGAL.privacy.title })).toBeInTheDocument();
  });
});

test("the router draws the homepage at / in multi mode", async () => {
  render(<Router pathname="/" multi />);
  expect(await screen.findByRole("heading", { level: 2, name: HOME.after.title })).toBeInTheDocument();
});
