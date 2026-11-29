import { useSyncExternalStore } from "react";

export const SUPPORTED_LOCALES = ["en", "fr", "es", "de", "it", "pt", "nl"] as const;
export type Locale = (typeof SUPPORTED_LOCALES)[number];
export type LanguagePref = "system" | Locale;

export const LOCALE_NAMES: Record<Locale, string> = {
  en: "English",
  fr: "Français",
  es: "Español",
  de: "Deutsch",
  it: "Italiano",
  pt: "Português",
  nl: "Nederlands",
};

export const LANG_KEY = "lore-language-v1";

const isLocale = (value: unknown): value is Locale =>
  typeof value === "string" && (SUPPORTED_LOCALES as readonly string[]).includes(value);

function local(): Storage | null {
  try {
    return typeof window !== "undefined" ? window.localStorage : null;
  } catch {
    return null;
  }
}

/** Match a BCP-47 tag (e.g. "fr-CA") to one of SUPPORTED_LOCALES, or null. */
export function matchLocale(tag: string | null | undefined): Locale | null {
  if (!tag) return null;
  const primary = tag.trim().toLowerCase().replace("_", "-").split("-", 1)[0];
  return isLocale(primary) ? primary : null;
}

/** Detect the user's preferred supported language from the browser, falling back to "en". */
export function detectBrowserLocale(): Locale {
  if (typeof navigator === "undefined") return "en";
  const candidates = Array.isArray(navigator.languages) && navigator.languages.length
    ? navigator.languages
    : navigator.language ? [navigator.language] : [];
  for (const tag of candidates) {
    const hit = matchLocale(tag);
    if (hit) return hit;
  }
  return "en";
}

export function loadLanguagePref(): LanguagePref {
  try {
    const saved = local()?.getItem(LANG_KEY);
    if (saved === "system") return "system";
    if (isLocale(saved)) return saved;
  } catch { /* ignore storage errors */ }
  return "system";
}

export function resolveLocale(pref: LanguagePref = loadLanguagePref()): Locale {
  return pref === "system" ? detectBrowserLocale() : pref;
}

// Reactive store backing both React hooks and the live Proxy exports in messages.ts.
let currentPref: LanguagePref = loadLanguagePref();
let currentLocale: Locale = resolveLocale(currentPref);
const listeners = new Set<() => void>();

function syncDocumentLang(locale: Locale): void {
  if (typeof document !== "undefined" && document.documentElement) {
    document.documentElement.lang = locale;
  }
}

syncDocumentLang(currentLocale);

function notify(): void {
  listeners.forEach((fn) => fn());
}

export function getLanguagePref(): LanguagePref {
  return currentPref;
}

export function getLocale(): Locale {
  return currentLocale;
}

export function applyLanguage(pref: LanguagePref): void {
  currentPref = pref;
  currentLocale = resolveLocale(pref);
  try {
    local()?.setItem(LANG_KEY, pref);
  } catch { /* lasts this visit */ }
  syncDocumentLang(currentLocale);
  notify();
}

/** Set a concrete locale directly (primarily for tests or direct switching). */
export function setLocale(locale: Locale): void {
  applyLanguage(locale);
}

/** Re-read preference from storage/browser (useful in tests after mutating localStorage). */
export function resetLocaleFromStorage(): void {
  currentPref = loadLanguagePref();
  currentLocale = resolveLocale(currentPref);
  syncDocumentLang(currentLocale);
  notify();
}

export function subscribeLocale(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function useLocale(): Locale {
  return useSyncExternalStore<Locale>(subscribeLocale, getLocale, () => "en");
}

export function useLanguagePref(): [LanguagePref, (pref: LanguagePref) => void] {
  const pref = useSyncExternalStore<LanguagePref>(subscribeLocale, getLanguagePref, () => "system");
  return [pref, applyLanguage];
}

export function formatNumber(n: number): string {
  return n.toLocaleString(getLocale());
}

export function formatList(items: string[]): string {
  if (items.length <= 1) return items[0] ?? "";
  try {
    if (typeof Intl !== "undefined" && "ListFormat" in Intl) {
      return new Intl.ListFormat(getLocale(), { style: "long", type: "conjunction" }).format(items);
    }
  } catch { /* fallback below */ }
  return items.length === 2
    ? `${items[0]} & ${items[1]}`
    : `${items.slice(0, -1).join(", ")} & ${items[items.length - 1]}`;
}
