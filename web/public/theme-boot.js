// Set the saved theme and language before first paint (no flash). A file, not an inline script, so the
// Content-Security-Policy can refuse every inline script (lore/web/headers.py).
try { var t = localStorage.getItem("lore-theme-v2") || localStorage.getItem("lore-theme"); if (t && t !== "system") document.documentElement.setAttribute("data-theme", t); } catch (e) {}
try { var l = localStorage.getItem("lore-language-v1"); if (l && l !== "system" && /^[a-z]{2}$/.test(l)) document.documentElement.lang = l; } catch (e) {}
