import { isSignedIn } from "./session";
import { formatStars } from "./stars";

test("stars are rounded down to the hundred, and fall back when unknown", () => {
  expect(formatStars("312")).toBe("300+");
  expect(formatStars("399")).toBe("300+");
  expect(formatStars("999")).toBe("900+");
  expect(formatStars("1000")).toBe("1k+");
  expect(formatStars("1287")).toBe("1.2k+");
  expect(formatStars("42")).toBe("42");
  for (const bad of [null, undefined, "", "many", "-3", "1.5"]) expect(formatStars(bad)).toBe("300+");
});

test("signed out without a document or a mark", () => {
  expect(isSignedIn(undefined)).toBe(false);
});
