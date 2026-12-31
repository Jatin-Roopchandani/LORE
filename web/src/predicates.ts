// Turkish names for the relationship verbs the extractor stores (SCREAMING_SNAKE_CASE) and for the profile aspects.
// A verb the table does not know is shown as stored, in lower case ("resembles").
const PREDICATE_TR: Record<string, string> = {
  ALLEGIANCE_TO: "bağlı", MEMBER_OF: "üyesi", LOCATED_IN: "bulunduğu yer", POSSESSES: "sahip",
  INTERACTS_WITH: "etkileşimde", OPPOSES: "karşı çıkıyor", LOVES: "seviyor", KILLS: "öldürüyor",
  BECOMES: "dönüşüyor", EXPERIENCES: "yaşıyor", PARENT_OF: "ebeveyni", CHILD_OF: "çocuğu",
  SIBLING_OF: "kardeşi", SPOUSE_OF: "eşi", IDENTIFIED_AS: "biliniyor", KNOWS: "tanıyor", MEETS: "tanışıyor",
  SPEAKS_TO: "konuşuyor", RELATED_TO: "akraba", FAMILY_OF: "ailesi", WORKS_FOR: "çalışıyor", HELPS: "yardım ediyor",
  BETRAYS: "ihanet ediyor", UNCATEGORIZED: "ilişkili",
};

const ASPECT_TR: Record<string, string> = {
  identity: "Kimlik", role: "Rol", nature: "Doğası", abilities: "Yetenekler", relationships: "İlişkiler",
  history: "Geçmiş", change: "Değişim", appearance: "Görünüm", personality: "Kişilik", motivation: "Amaç",
  goals: "Hedefler", status: "Durum", origin: "Köken", location: "Konum", description: "Tanım", summary: "Özet",
};

/** The verb a reader sees: Turkish when known, else the stored verb in lower case. */
export const prettyPredicate = (p: string): string => PREDICATE_TR[p.toUpperCase().replace(/\s+/g, "_")] ?? p.toLowerCase().replace(/_/g, " ");

/** A profile aspect heading: Turkish when known, else capitalised as stored. */
export const aspectLabel = (name: string): string =>
  ASPECT_TR[name.toLowerCase()] ?? name.charAt(0).toUpperCase() + name.slice(1).replace(/_/g, " ");
