// Set the saved theme before first paint (no flash). A file, not an inline script, so the Content-Security-Policy
// can refuse every inline script (lore/web/headers.py). The theme blocks themselves are the themes-*.css stylesheet.
// The same keys, in the same order, as src/theme.ts (themeBoot.test.ts holds the two together).
try {
  var t = localStorage.getItem("lore-theme-v3");
  // Older keys stored "system" on every first visit, so only a real theme carries over from them.
  if (t === null) t = ["lore-theme-v2", "lore-theme"].map(function (k) { return localStorage.getItem(k); })
    .filter(function (v) { return v && v !== "system"; })[0];
  if (t) document.documentElement.setAttribute("data-theme", t);
} catch (e) {}
