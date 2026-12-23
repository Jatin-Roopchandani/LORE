// public/theme-boot.js runs before the app and cannot import it: these hold it to what theme.ts saves and reads.
import boot from "../public/theme-boot.js?raw";
import { applyTheme, loadTheme, OLDER_THEME_KEYS, saveTheme } from "./theme";
import { DEFAULT_THEME, THEME_IDS } from "./themes";

const root = document.documentElement;
beforeEach(() => { localStorage.clear(); root.removeAttribute("data-theme"); });

// What the page shows before the app runs, then what the app itself makes of the same storage.
function bootThenApp() {
  new Function(boot)();
  const booted = root.getAttribute("data-theme") ?? DEFAULT_THEME; // no attribute is the default theme
  applyTheme(loadTheme());
  return { booted, app: root.getAttribute("data-theme") };
}

test.each(THEME_IDS)("a saved %s is there before the first paint", (id) => {
  saveTheme(id);
  root.removeAttribute("data-theme");
  expect(bootThenApp()).toEqual({ booted: id, app: id });
});

test.each([
  ["nothing saved", []],
  ["an old 'system' only", ["system", "system"]],
  ["an old real theme", ["dark"]],
  ["'system' then an older real theme", ["system", "dark"]],
])("boot and app agree with %s", (_name, older) => {
  older.forEach((value, i) => localStorage.setItem(OLDER_THEME_KEYS[i], value));
  const { booted, app } = bootThenApp();
  expect(booted).toBe(app);
});
