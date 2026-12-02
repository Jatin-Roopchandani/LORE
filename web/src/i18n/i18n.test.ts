import { afterEach, describe, expect, test } from "vitest";
import { applyLanguage, getLocale, LANG_KEY, matchLocale, setLocale, SUPPORTED_LOCALES } from "./locale";
import { formatAspect, formatBeatKind, formatPredicate } from "./catalog";
import { EXPLORE, LIBRARY, SETTINGS, UI } from "../messages";

afterEach(() => {
  localStorage.removeItem(LANG_KEY);
  setLocale("en");
});

describe("i18n locale switching", () => {
  test("matches BCP-47 tags to supported European locales", () => {
    expect(matchLocale("fr-FR")).toBe("fr");
    expect(matchLocale("de-AT")).toBe("de");
    expect(matchLocale("pt_BR")).toBe("pt");
    expect(matchLocale("es-MX")).toBe("es");
    expect(matchLocale("it")).toBe("it");
    expect(matchLocale("nl-BE")).toBe("nl");
    expect(matchLocale("ja-JP")).toBeNull();
  });

  test("persists selection, updates documentElement.lang, and switches messages live", () => {
    expect(getLocale()).toBe("en");
    expect(SETTINGS.title).toBe("Settings");

    applyLanguage("fr");
    expect(getLocale()).toBe("fr");
    expect(localStorage.getItem(LANG_KEY)).toBe("fr");
    expect(document.documentElement.lang).toBe("fr");
    expect(SETTINGS.title).toBe("Paramètres");
    expect(UI.ask).toBe("Demander");
    expect(EXPLORE.tabs.profile).toBe("Fiche");
    expect(LIBRARY.duration(null)).toBe("quelques minutes");
    expect(LIBRARY.duration(30)).toBe("moins d’une minute");
    expect(LIBRARY.left(300, true)).toBe("~5 min restantes (plus quelques minutes)");
    expect(formatPredicate("LOVES")).toBe("aime");
    expect(formatAspect("history")).toBe("Histoire");
    expect(formatBeatKind("decision")).toBe("Décision");

    applyLanguage("de");
    expect(document.documentElement.lang).toBe("de");
    expect(SETTINGS.title).toBe("Einstellungen");
    expect(UI.ask).toBe("Fragen");
    expect(formatPredicate("KILLS")).toBe("tötet");
  });

  test("every supported European locale translates core navigation and falls back cleanly", () => {
    for (const locale of SUPPORTED_LOCALES) {
      setLocale(locale);
      expect(SETTINGS.title.length).toBeGreaterThan(0);
      expect(SETTINGS.language.length).toBeGreaterThan(0);
      expect(UI.ask.length).toBeGreaterThan(0);
      // Nested records merge with English fallback so every tab label is always defined.
      expect(SETTINGS.tabs.appearance.length).toBeGreaterThan(0);
      expect(SETTINGS.tabs.mcp.length).toBeGreaterThan(0);
    }
  });
});
