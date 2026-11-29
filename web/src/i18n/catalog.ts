import { getLocale, type Locale } from "./locale";

// Each locale file provides a deep-partial override of the catalogs in messages.ts.
// Using Record<string, unknown> keeps individual locale files lightweight while
// messages.ts preserves full static TypeScript types for every caller.
export type LocaleCatalog = Record<string, Record<string, unknown>>;

const catalogs: Partial<Record<Locale, LocaleCatalog>> = {};

export function registerLocale(locale: Locale, catalog: LocaleCatalog): void {
  catalogs[locale] = catalog;
}

export function getCatalog(locale: Locale = getLocale()): LocaleCatalog | undefined {
  return catalogs[locale];
}

function isPlainObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

/** Wrap an English base catalog in a live Proxy that resolves properties in the
 * active UI locale, falling back to English for any omitted key. */
export function localized<T extends object>(section: string, base: T): T {
  return new Proxy(base, {
    get(target, prop, receiver) {
      const baseVal = Reflect.get(target, prop, receiver);
      if (typeof prop !== "string") return baseVal;
      const locale = getLocale();
      if (locale === "en") return baseVal;
      const sec = catalogs[locale]?.[section];
      if (!sec || !(prop in sec)) return baseVal;
      const overrideVal = sec[prop];
      if (overrideVal === undefined) return baseVal;
      if (isPlainObject(baseVal) && isPlainObject(overrideVal)) {
        return { ...baseVal, ...overrideVal };
      }
      return overrideVal;
    },
  });
}

// Curated graph predicates (lore/resolve/predicates.py) translated for display.
export const PREDICATE_LABELS: Record<Locale, Record<string, string>> = {
  en: {
    ALLEGIANCE_TO: "allegiance to",
    MEMBER_OF: "member of",
    LOCATED_IN: "located in",
    POSSESSES: "possesses",
    INTERACTS_WITH: "interacts with",
    OPPOSES: "opposes",
    LOVES: "loves",
    KILLS: "kills",
    BECOMES: "becomes",
    EXPERIENCES: "experiences",
    IDENTIFIED_AS: "identified as",
    UNCATEGORIZED: "uncategorized",
  },
  fr: {
    ALLEGIANCE_TO: "allégeance à",
    MEMBER_OF: "membre de",
    LOCATED_IN: "situé dans",
    POSSESSES: "possède",
    INTERACTS_WITH: "interagit avec",
    OPPOSES: "s’oppose à",
    LOVES: "aime",
    KILLS: "tue",
    BECOMES: "devient",
    EXPERIENCES: "vit",
    IDENTIFIED_AS: "identifié comme",
    UNCATEGORIZED: "non classé",
  },
  es: {
    ALLEGIANCE_TO: "lealtad a",
    MEMBER_OF: "miembro de",
    LOCATED_IN: "ubicado en",
    POSSESSES: "posee",
    INTERACTS_WITH: "interactúa con",
    OPPOSES: "se opone a",
    LOVES: "ama a",
    KILLS: "mata a",
    BECOMES: "se convierte en",
    EXPERIENCES: "experimenta",
    IDENTIFIED_AS: "identificado como",
    UNCATEGORIZED: "sin clasificar",
  },
  de: {
    ALLEGIANCE_TO: "treu gegenüber",
    MEMBER_OF: "Mitglied von",
    LOCATED_IN: "befindet sich in",
    POSSESSES: "besitzt",
    INTERACTS_WITH: "interagiert mit",
    OPPOSES: "stellt sich gegen",
    LOVES: "liebt",
    KILLS: "tötet",
    BECOMES: "wird zu",
    EXPERIENCES: "erlebt",
    IDENTIFIED_AS: "identifiziert als",
    UNCATEGORIZED: "unkategorisiert",
  },
  it: {
    ALLEGIANCE_TO: "fedeltà a",
    MEMBER_OF: "membro di",
    LOCATED_IN: "situato in",
    POSSESSES: "possiede",
    INTERACTS_WITH: "interagisce con",
    OPPOSES: "si oppone a",
    LOVES: "ama",
    KILLS: "uccide",
    BECOMES: "diventa",
    EXPERIENCES: "vive",
    IDENTIFIED_AS: "identificato come",
    UNCATEGORIZED: "non classificato",
  },
  pt: {
    ALLEGIANCE_TO: "lealdade a",
    MEMBER_OF: "membro de",
    LOCATED_IN: "localizado em",
    POSSESSES: "possui",
    INTERACTS_WITH: "interage com",
    OPPOSES: "opõe-se a",
    LOVES: "ama",
    KILLS: "mata",
    BECOMES: "torna-se",
    EXPERIENCES: "vivencia",
    IDENTIFIED_AS: "identificado como",
    UNCATEGORIZED: "sem categoria",
  },
  nl: {
    ALLEGIANCE_TO: "trouw aan",
    MEMBER_OF: "lid van",
    LOCATED_IN: "gelegen in",
    POSSESSES: "bezit",
    INTERACTS_WITH: "heeft contact met",
    OPPOSES: "verzet zich tegen",
    LOVES: "houdt van",
    KILLS: "doodt",
    BECOMES: "wordt",
    EXPERIENCES: "ervaart",
    IDENTIFIED_AS: "geïdentificeerd als",
    UNCATEGORIZED: "niet gecategoriseerd",
  },
};

export const ASPECT_LABELS: Record<Locale, Record<string, string>> = {
  en: { identity: "Identity", role: "Role", nature: "Nature", abilities: "Abilities", relationships: "Relationships", history: "History", change: "Change" },
  fr: { identity: "Identité", role: "Rôle", nature: "Nature", abilities: "Capacités", relationships: "Relations", history: "Histoire", change: "Évolution" },
  es: { identity: "Identidad", role: "Papel", nature: "Naturaleza", abilities: "Habilidades", relationships: "Relaciones", history: "Historia", change: "Cambio" },
  de: { identity: "Identität", role: "Rolle", nature: "Wesen", abilities: "Fähigkeiten", relationships: "Beziehungen", history: "Geschichte", change: "Entwicklung" },
  it: { identity: "Identità", role: "Ruolo", nature: "Natura", abilities: "Abilità", relationships: "Relazioni", history: "Storia", change: "Cambiamento" },
  pt: { identity: "Identidade", role: "Papel", nature: "Natureza", abilities: "Habilidades", relationships: "Relações", history: "História", change: "Mudança" },
  nl: { identity: "Identiteit", role: "Rol", nature: "Aard", abilities: "Vaardigheden", relationships: "Relaties", history: "Geschiedenis", change: "Verandering" },
};

export const BEAT_KIND_LABELS: Record<Locale, Record<string, string>> = {
  en: { action: "Action", decision: "Decision", feeling: "Feeling", treatment: "Treatment", change: "Change" },
  fr: { action: "Action", decision: "Décision", feeling: "Sentiment", treatment: "Comportement", change: "Changement" },
  es: { action: "Acción", decision: "Decisión", feeling: "Sentimiento", treatment: "Trato", change: "Cambio" },
  de: { action: "Handlung", decision: "Entscheidung", feeling: "Gefühl", treatment: "Umgang", change: "Wandel" },
  it: { action: "Azione", decision: "Decisione", feeling: "Sentimento", treatment: "Comportamento", change: "Cambiamento" },
  pt: { action: "Ação", decision: "Decisão", feeling: "Sentimento", treatment: "Tratamento", change: "Mudança" },
  nl: { action: "Actie", decision: "Beslissing", feeling: "Gevoel", treatment: "Omgang", change: "Verandering" },
};

export function formatPredicate(p: string): string {
  const key = p.toUpperCase();
  const table = PREDICATE_LABELS[getLocale()] ?? PREDICATE_LABELS.en;
  return table[key] ?? p.toLowerCase().replace(/_/g, " ");
}

export function formatAspect(name: string): string {
  const key = name.toLowerCase();
  const table = ASPECT_LABELS[getLocale()] ?? ASPECT_LABELS.en;
  return table[key] ?? (name.charAt(0).toUpperCase() + name.slice(1).replace(/_/g, " "));
}

export function formatBeatKind(kind: string): string {
  const key = kind.toLowerCase();
  const table = BEAT_KIND_LABELS[getLocale()] ?? BEAT_KIND_LABELS.en;
  return table[key] ?? (kind.charAt(0).toUpperCase() + kind.slice(1).replace(/_/g, " "));
}
