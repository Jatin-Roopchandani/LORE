import { errorMessage, UI } from "./messages";

const now = new Date("2026-10-07T20:40:00-07:00");
const resetsAt = "2026-10-08T00:00:00-07:00";

test("budget names Gemini and the time left when internals show", () => {
  const m = errorMessage({ code: "budget_exhausted", message: "" }, { showInternals: true, resetsAt, now });
  expect(m.text).toBe("Today's Gemini requests are used up. They reset at midnight Pacific (in about 3h 20m).");
});

test("budget hides the provider when internals are off", () => {
  const m = errorMessage({ code: "budget_exhausted", message: "" }, { showInternals: false, resetsAt, now });
  expect(m.text).not.toMatch(/Gemini/);
});

test("a stopped embedding model: the server's own advice locally, how to check on a self-hosted server, no detail otherwise", () => {
  const err = { code: "search_unavailable", message: "Ollama isn't answering at http://localhost:11434. Start it, then try again." };
  expect(errorMessage(err, { showInternals: true })).toMatchObject({ text: err.message, retry: true });
  expect(errorMessage(err, { showInternals: false }).text).not.toMatch(/Ollama|localhost/);
  document.head.innerHTML = '<meta name="lore-selfhost" content="1">';
  expect(errorMessage(err, { showInternals: false }).command).toContain("lore diagnose");
  document.head.innerHTML = "";
});

test("a plain upstream_unavailable gets the busy text and no command", () => {
  const m = errorMessage({ code: "upstream_unavailable", message: "503 overloaded" }, { showInternals: true });
  expect(m.text).toContain("Gemini is busy");
  expect(m.command).toBeUndefined();
});

test("unknown codes fall back to the server's message", () => {
  expect(errorMessage({ code: "weird", message: "it broke" }, { showInternals: true }).text).toBe("it broke");
});

test("forbidden explains the address and offers no retry", () => {
  const m = errorMessage({ code: "forbidden", message: "" }, { showInternals: true });
  expect(m.text).toBe("This page isn't allowed to talk to LORE. Open it from the address lore ui printed.");
  expect(m.retry).toBeUndefined();
});

test("the interpretive kinds are labelled and have tooltips, with no judgement string left", () => {
  expect(UI.kindLabel).toEqual({ reading: "LORE's reading", counter: "The other side", limit: "What the books don't settle" });
  expect(UI.counterNote).toMatch(/other side/);
  expect(UI).not.toHaveProperty("judgementNote");
});

test("the reading note says it is an interpretation, not a statement from the book", () => {
  expect(UI.readingNote).toBe("A reading of the cited facts, not a direct statement from the book.");
});
