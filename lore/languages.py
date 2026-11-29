"""Language registry, detection, and per-language linguistic resources.

Centralizes every language-specific list and rule used across ingestion,
chunking, entity resolution, keyword search, synthesis, and prose writing so
non-English European books work end to end without duplicating word lists.

Supported first-class European languages:
  en (English), fr (French), es (Spanish), de (German),
  it (Italian), pt (Portuguese), nl (Dutch).

Every lookup accepts a BCP-47 / ISO-639 tag (e.g. ``"fr-FR"``, ``"deu"``) and
falls back cleanly to ``"en"`` when unknown or omitted so existing English
behaviour is preserved byte for byte.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_ANSWER_LANGUAGE: ContextVar[str] = ContextVar("lore_answer_language", default="en")


def current_answer_language() -> str:
    """The active UI/answer language for the current async query context."""
    return _ANSWER_LANGUAGE.get()


@contextmanager
def answer_language_scope(language: str | None) -> Iterator[str]:
    """Bind the answer language for the duration of a query."""
    code = normalize_language(language)
    token = _ANSWER_LANGUAGE.set(code)
    try:
        yield code
    finally:
        _ANSWER_LANGUAGE.reset(token)

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "fr", "es", "de", "it", "pt", "nl")

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "fr": "French",
    "es": "Spanish",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "pl": "Polish",
    "sv": "Swedish",
    "da": "Danish",
    "no": "Norwegian",
    "fi": "Finnish",
    "cs": "Czech",
    "ro": "Romanian",
    "el": "Greek",
    "ru": "Russian",
}

NATIVE_NAMES: dict[str, str] = {
    "en": "English",
    "fr": "Français",
    "es": "Español",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "nl": "Nederlands",
}

# ISO 639-2/B, 639-2/T and common aliases -> ISO 639-1.
_ISO_ALIASES: dict[str, str] = {
    "en": "en", "eng": "en", "english": "en",
    "fr": "fr", "fra": "fr", "fre": "fr", "french": "fr", "français": "fr", "francais": "fr",
    "es": "es", "spa": "es", "spanish": "es", "español": "es", "espanol": "es",
    "de": "de", "deu": "de", "ger": "de", "german": "de", "deutsch": "de",
    "it": "it", "ita": "it", "italian": "it", "italiano": "it",
    "pt": "pt", "por": "pt", "portuguese": "pt", "português": "pt", "portugues": "pt",
    "nl": "nl", "nld": "nl", "dut": "nl", "dutch": "nl", "nederlands": "nl",
    "pl": "pl", "pol": "pl", "polish": "pl",
    "sv": "sv", "swe": "sv", "swedish": "sv",
    "da": "da", "dan": "da", "danish": "da",
    "no": "no", "nob": "no", "nno": "no", "nor": "no", "norwegian": "no",
    "fi": "fi", "fin": "fi", "finnish": "fi",
    "cs": "cs", "ces": "cs", "cze": "cs", "czech": "cs",
    "ro": "ro", "ron": "ro", "rum": "ro", "romanian": "ro",
    "el": "el", "ell": "el", "gre": "el", "greek": "el",
    "ru": "ru", "rus": "ru", "russian": "ru",
}

# pysbd supported language codes; Portuguese is closely matched by Spanish
# sentence-boundary rules when pysbd does not ship a dedicated `pt` module.
PYSBD_LANGUAGE_FALLBACK: dict[str, str] = {
    "pt": "es",
    "sv": "da",
    "no": "da",
}


def parse_language_tag(tag: str | None) -> str | None:
    """Normalize a BCP-47 / ISO-639 tag (e.g. 'fr-CA', 'deu') to ISO 639-1,
    or None when blank or unrecognised."""
    if not tag:
        return None
    cleaned = tag.strip().lower().replace("_", "-")
    if not cleaned:
        return None
    primary = cleaned.split("-", 1)[0]
    if primary in _ISO_ALIASES:
        return _ISO_ALIASES[primary]
    if len(primary) == 2 and primary.isalpha() and primary.isascii():
        return primary
    return None


def normalize_language(tag: str | None, default: str = "en") -> str:
    """Return a canonical ISO 639-1 code, falling back to `default`."""
    return parse_language_tag(tag) or default


def language_name(tag: str | None) -> str:
    code = normalize_language(tag)
    return LANGUAGE_NAMES.get(code, code)


def is_supported_ui_language(tag: str | None) -> bool:
    code = parse_language_tag(tag)
    return code in SUPPORTED_LANGUAGES


# --- Pure-Python text language detection -------------------------------------

_DETECT_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)

# High-frequency function words (distinctive enough to separate European prose
# cleanly on even a single paragraph, zero third-party dependencies).
_DETECT_MARKERS: dict[str, frozenset[str]] = {
    "en": frozenset({
        "the", "and", "that", "have", "with", "this", "from", "they", "would",
        "there", "their", "what", "which", "were", "when", "been", "could",
        "into", "him", "his", "she", "her", "was", "not", "you", "but", "had",
    }),
    "fr": frozenset({
        "les", "des", "une", "dans", "pour", "qui", "que", "pas", "plus",
        "avec", "tout", "mais", "comme", "elle", "nous", "vous", "sont",
        "était", "avait", "cette", "être", "fait", "aussi", "leur", "aux",
        "ses", "est", "sur", "par", "lui", "ils", "sans", "être",
    }),
    "es": frozenset({
        "los", "las", "una", "con", "por", "para", "como", "pero", "más",
        "sus", "todo", "esta", "este", "había", "estaba", "cuando", "entre",
        "sin", "sobre", "también", "muy", "era", "desde", "donde", "del",
        "que", "ella", "ellos", "hacia", "hasta", "porque", "dijo",
    }),
    "de": frozenset({
        "der", "die", "das", "und", "nicht", "ich", "sie", "ein", "eine",
        "mit", "sich", "auf", "für", "ist", "war", "dem", "den", "des",
        "von", "zu", "auch", "noch", "wie", "aber", "aus", "hat", "hatte",
        "nach", "bei", "über", "oder", "wenn", "doch", "nur", "wir", "ihr",
    }),
    "it": frozenset({
        "che", "non", "per", "una", "con", "sono", "della", "delle", "degli",
        "nella", "nelle", "anche", "come", "tutto", "questa", "questo",
        "aveva", "erano", "essere", "suo", "sua", "loro", "poi", "molto",
        "dopo", "perché", "quando", "così", "gli", "nel", "dal", "alla",
    }),
    "pt": frozenset({
        "que", "não", "uma", "com", "para", "por", "mais", "como", "mas",
        "foi", "ele", "ela", "seu", "sua", "dos", "das", "pelo", "pela",
        "num", "numa", "estava", "tinha", "muito", "também", "quando",
        "ainda", "sem", "sobre", "entre", "depois", "até", "disse", "isso",
    }),
    "nl": frozenset({
        "het", "een", "van", "dat", "niet", "met", "voor", "zijn", "maar",
        "ook", "als", "aan", "nog", "wel", "uit", "had", "was", "hij",
        "zij", "naar", "over", "door", "bij", "deze", "toen", "waar",
        "meer", "geen", "werd", "heeft", "hun", "zij", "haar", "toch",
    }),
}

# Script / diacritic bonuses for strong disambiguation between close pairs.
_CHAR_CUES: dict[str, tuple[str, ...]] = {
    "de": ("ß", "ä", "ö", "ü"),
    "es": ("ñ", "¿", "¡"),
    "pt": ("ã", "õ", "ç"),
    "fr": ("œ", "ê", "è", "ç", "à"),
    "it": ("ò", "ù", "ì"),
}


def detect_language(text: str, hint: str | None = None, *, default: str = "en") -> str:
    """Detect a book or passage's language.

    Trusts a valid metadata `hint` (e.g. EPUB ``dc:language``) when present;
    otherwise scores the opening prose against European function-word lists.
    """
    parsed_hint = parse_language_tag(hint)
    if parsed_hint:
        return parsed_hint
    sample = unicodedata.normalize("NFC", (text or "")[:24_000]).casefold()
    words = _DETECT_WORD.findall(sample)
    if len(words) < 12:
        return default
    counts = Counter(words)
    total = len(words)
    scores: dict[str, float] = {}
    for lang, markers in _DETECT_MARKERS.items():
        hits = sum(counts[w] for w in markers if w in counts)
        score = hits / total
        cues = _CHAR_CUES.get(lang, ())
        if cues:
            cue_hits = sum(sample.count(ch) for ch in cues)
            score += min(0.03, cue_hits / max(len(sample), 1) * 1.5)
        scores[lang] = score
    best_lang, best_score = max(scores.items(), key=lambda kv: kv[1])
    if best_score < 0.04:
        return default
    return best_lang


# --- Normalization, honorifics, articles & pronouns --------------------------

HONORIFICS_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({
        "mr", "mrs", "miss", "ms", "dr", "doctor", "sir", "madam", "lady", "lord",
        "captain", "colonel", "major", "general", "king", "queen", "prince",
        "princess", "st", "saint", "father", "mother", "uncle", "aunt",
    }),
    "fr": frozenset({
        "m", "mr", "mme", "mlle", "monsieur", "madame", "mademoiselle",
        "dr", "docteur", "professeur", "maître", "maitre", "sire", "dame",
        "seigneur", "comte", "comtesse", "duc", "duchesse", "baron", "baronne",
        "marquis", "marquise", "capitaine", "colonel", "commandant", "général",
        "general", "roi", "reine", "prince", "princesse", "st", "ste", "saint",
        "sainte", "père", "pere", "mère", "mere", "oncle", "tante", "abbé", "abbe",
    }),
    "es": frozenset({
        "sr", "sra", "srta", "señor", "senor", "señora", "senora", "señorita",
        "senorita", "don", "doña", "dona", "dr", "dra", "doctor", "doctora",
        "profesor", "profesora", "capitán", "capitan", "coronel", "comandante",
        "general", "rey", "reina", "príncipe", "principe", "princesa", "conde",
        "condesa", "duque", "duquesa", "san", "santa", "santo", "padre", "madre",
        "tío", "tio", "tía", "tia", "fray",
    }),
    "de": frozenset({
        "hr", "herr", "herrn", "fr", "frau", "fräulein", "fraeulein", "dr",
        "doktor", "prof", "professor", "graf", "gräfin", "graefin", "herzog",
        "herzogin", "baron", "baronin", "freiherr", "hauptmann", "kapitän",
        "kapitaen", "oberst", "major", "general", "könig", "koenig", "königin",
        "koenigin", "prinz", "prinzessin", "sankt", "st", "vater", "mutter",
        "onkel", "tante", "meister",
    }),
    "it": frozenset({
        "sig", "sigg", "signor", "signore", "signora", "signorina", "don",
        "donna", "dott", "dottore", "dottoressa", "prof", "professore",
        "professoressa", "capitano", "colonnello", "maggiore", "generale",
        "re", "regina", "principe", "principessa", "conte", "contessa", "duca",
        "duchessa", "barone", "baronessa", "san", "santo", "santa", "padre",
        "madre", "zio", "zia", "messer", "madonna", "fra",
    }),
    "pt": frozenset({
        "sr", "sra", "srta", "senhor", "senhora", "senhorita", "dom", "dona",
        "dr", "dra", "doutor", "doutora", "professor", "professora", "capitão",
        "capitao", "coronel", "major", "general", "rei", "rainha", "príncipe",
        "principe", "princesa", "conde", "condessa", "duque", "duquesa", "são",
        "sao", "santo", "santa", "padre", "mãe", "mae", "tio", "tia", "frei",
    }),
    "nl": frozenset({
        "dhr", "mr", "mevr", "mw", "meneer", "mijnheer", "mevrouw", "juffrouw",
        "dr", "dokter", "prof", "professor", "kapitein", "kolonel", "majoor",
        "generaal", "koning", "koningin", "prins", "prinses", "graaf", "gravin",
        "hertog", "hertogin", "baron", "barones", "sint", "st", "vader",
        "moeder", "oom", "tante",
    }),
}

TITLE_SPELLINGS_BY_LANG: dict[str, dict[str, str]] = {
    "en": {"dr": "doctor", "st": "saint", "ms": "miss"},
    "fr": {"m": "monsieur", "mr": "monsieur", "mme": "madame", "mlle": "mademoiselle",
           "dr": "docteur", "st": "saint", "ste": "sainte"},
    "es": {"sr": "señor", "sra": "señora", "srta": "señorita", "dr": "doctor", "dra": "doctora"},
    "de": {"hr": "herr", "herrn": "herr", "fr": "frau", "dr": "doktor", "prof": "professor", "st": "sankt"},
    "it": {"sig": "signor", "signore": "signor", "dott": "dottore", "prof": "professore"},
    "pt": {"sr": "senhor", "sra": "senhora", "srta": "senhorita", "dr": "doutor", "dra": "doutora"},
    "nl": {"dhr": "meneer", "mijnheer": "meneer", "mevr": "mevrouw", "mw": "mevrouw",
           "dr": "dokter", "prof": "professor", "st": "sint"},
}

ARTICLES_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({"the", "a", "an"}),
    "fr": frozenset({"le", "la", "les", "l", "un", "une", "des", "du", "au", "aux"}),
    "es": frozenset({"el", "la", "los", "las", "un", "una", "unos", "unas", "al", "del"}),
    "de": frozenset({"der", "die", "das", "den", "dem", "des", "ein", "eine", "einem", "einen", "einer", "eines"}),
    "it": frozenset({"il", "lo", "la", "l", "i", "gli", "le", "un", "uno", "una"}),
    "pt": frozenset({"o", "a", "os", "as", "um", "uma", "uns", "umas"}),
    "nl": frozenset({"de", "het", "een"}),
}

DETERMINERS_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({
        "the", "a", "an", "this", "that", "these", "those",
        "my", "your", "his", "her", "its", "our", "their",
    }),
    "fr": frozenset({
        "le", "la", "les", "l", "un", "une", "des", "du", "ce", "cet", "cette", "ces",
        "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses",
        "notre", "nos", "votre", "vos", "leur", "leurs",
    }),
    "es": frozenset({
        "el", "la", "los", "las", "un", "una", "unos", "unas",
        "este", "esta", "estos", "estas", "ese", "esa", "esos", "esas",
        "aquel", "aquella", "aquellos", "aquellas",
        "mi", "mis", "tu", "tus", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras",
    }),
    "de": frozenset({
        "der", "die", "das", "den", "dem", "des", "ein", "eine", "einem", "einen", "einer", "eines",
        "dieser", "diese", "dieses", "diesen", "diesem", "jener", "jene", "jenes",
        "mein", "meine", "meinen", "meinem", "meiner", "dein", "deine",
        "sein", "seine", "seinen", "seinem", "ihr", "ihre", "ihren", "ihrem",
        "unser", "unsere", "euer", "eure",
    }),
    "it": frozenset({
        "il", "lo", "la", "l", "i", "gli", "le", "un", "uno", "una",
        "questo", "questa", "questi", "queste", "quello", "quella", "quelli", "quelle",
        "mio", "mia", "miei", "mie", "tuo", "tua", "suo", "sua", "suoi", "sue",
        "nostro", "nostra", "vostro", "vostra", "loro",
    }),
    "pt": frozenset({
        "o", "a", "os", "as", "um", "uma", "uns", "umas",
        "este", "esta", "estes", "estas", "esse", "essa", "esses", "essas",
        "aquele", "aquela", "aqueles", "aquelas",
        "meu", "minha", "meus", "minhas", "teu", "tua", "seu", "sua", "seus", "suas",
        "nosso", "nossa", "nossos", "nossas",
    }),
    "nl": frozenset({
        "de", "het", "een", "deze", "dit", "die", "dat",
        "mijn", "jouw", "je", "zijn", "haar", "ons", "onze", "jullie", "hun",
    }),
}

PRONOUNS_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({
        "i", "he", "she", "we", "they", "you", "it",
        "me", "him", "her", "us", "them",
    }),
    "fr": frozenset({
        "je", "j", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles",
        "me", "moi", "te", "toi", "lui", "leur", "eux", "se", "soi",
    }),
    "es": frozenset({
        "yo", "tú", "tu", "él", "el", "ella", "usted", "nosotros", "nosotras",
        "vosotros", "vosotras", "ellos", "ellas", "ustedes", "me", "te", "se",
        "nos", "os", "lo", "la", "le", "les", "mí", "mi", "ti", "sí",
    }),
    "de": frozenset({
        "ich", "du", "er", "sie", "es", "wir", "ihr", "man",
        "mich", "mir", "dich", "dir", "ihn", "ihm", "uns", "euch", "ihnen", "sich",
    }),
    "it": frozenset({
        "io", "tu", "lui", "lei", "egli", "ella", "esso", "essa", "noi", "voi",
        "loro", "essi", "esse", "me", "te", "sé", "mi", "ti", "ci", "vi", "si",
    }),
    "pt": frozenset({
        "eu", "tu", "ele", "ela", "você", "voce", "nós", "nos", "vós", "vos",
        "eles", "elas", "vocês", "voces", "mim", "ti", "si", "me", "te", "se", "lhe", "lhes",
    }),
    "nl": frozenset({
        "ik", "jij", "je", "u", "hij", "zij", "ze", "het", "wij", "we", "jullie",
        "mij", "me", "jou", "hem", "haar", "ons", "hen", "hun", "zich",
    }),
}

NARRATOR_WORDS_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({"narrator"}),
    "fr": frozenset({"narrateur", "narratrice"}),
    "es": frozenset({"narrador", "narradora"}),
    "de": frozenset({"erzähler", "erzählerin", "erzaehler", "erzaehlerin"}),
    "it": frozenset({"narratore", "narratrice"}),
    "pt": frozenset({"narrador", "narradora"}),
    "nl": frozenset({"verteller", "vertelster"}),
}

NARRATOR_REFERENCES_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({
        "i", "me", "my", "myself", "we", "us", "our", "ourselves",
        "narrator", "the narrator",
    }),
    "fr": frozenset({
        "je", "j'", "moi", "mon", "ma", "mes", "moi-même", "nous", "notre", "nos",
        "narrateur", "le narrateur", "narratrice", "la narratrice",
    }),
    "es": frozenset({
        "yo", "me", "mi", "mí", "nosotros", "nosotras", "nos", "nuestro", "nuestra",
        "narrador", "el narrador", "narradora", "la narradora",
    }),
    "de": frozenset({
        "ich", "mich", "mir", "mein", "meine", "wir", "uns", "unser", "unsere",
        "erzähler", "der erzähler", "erzählerin", "die erzählerin",
    }),
    "it": frozenset({
        "io", "me", "mi", "mio", "mia", "noi", "ci", "nostro", "nostra",
        "narratore", "il narratore", "narratrice", "la narratrice",
    }),
    "pt": frozenset({
        "eu", "me", "mim", "meu", "minha", "nós", "nos", "nosso", "nossa",
        "narrador", "o narrador", "narradora", "a narradora",
    }),
    "nl": frozenset({
        "ik", "mij", "me", "mijn", "wij", "we", "ons", "onze",
        "verteller", "de verteller", "vertelster", "de vertelster",
    }),
}

GENERIC_ROLES_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset({
        "inspector", "captain", "doctor", "sergeant", "colonel", "major",
        "professor", "landlady", "detective", "constable", "officer", "police",
        "prisoner", "stranger", "servant", "companion", "friend", "elder",
        "prophet", "boy", "girl", "man", "woman", "lady", "gentleman",
        "brother", "sister", "son", "daughter", "wife", "husband", "child",
        "inspectors", "captains", "doctors", "sergeants", "colonels", "majors",
        "professors", "detectives", "constables", "officers", "prisoners",
        "strangers", "servants", "companions", "friends", "elders",
        "boys", "girls", "men", "women", "ladies", "gentlemen",
        "brothers", "sisters", "sons", "daughters", "wives", "husbands", "children",
    }),
    "fr": frozenset({
        "inspecteur", "capitaine", "docteur", "médecin", "sergent", "colonel",
        "commandant", "professeur", "détective", "officier", "policier", "police",
        "prisonnier", "étranger", "inconnue", "inconnu", "serviteur", "domestique",
        "compagnon", "ami", "amie", "ancien", "prophète", "garçon", "fille",
        "homme", "femme", "dame", "monsieur", "frère", "sœur", "fils", "épouse",
        "mari", "enfant", "hommes", "femmes", "enfants", "amis", "serviteurs",
        "soldat", "soldats", "garde", "gardes", "vieillard",
    }),
    "es": frozenset({
        "inspector", "capitán", "doctor", "médico", "sargento", "coronel",
        "comandante", "profesor", "detective", "oficial", "policía", "prisionero",
        "desconocido", "extraño", "criado", "sirviente", "compañero", "amigo",
        "amiga", "anciano", "profeta", "chico", "chica", "niño", "niña", "hombre",
        "mujer", "dama", "caballero", "hermano", "hermana", "hijo", "hija",
        "esposa", "marido", "hombres", "mujeres", "niños", "amigos", "soldado",
    }),
    "de": frozenset({
        "inspektor", "kommissar", "kapitän", "hauptmann", "doktor", "arzt",
        "oberst", "major", "professor", "detektiv", "offizier", "polizist",
        "gefangener", "fremder", "diener", "begleiter", "freund", "freundin",
        "ältester", "prophet", "junge", "mädchen", "mann", "frau", "dame",
        "herr", "bruder", "schwester", "sohn", "tochter", "ehefrau", "ehemann",
        "kind", "männer", "frauen", "kinder", "freunde", "soldat", "soldaten",
    }),
    "it": frozenset({
        "ispettore", "capitano", "dottore", "medico", "sergente", "colonnello",
        "maggiore", "professore", "detective", "ufficiale", "poliziotto",
        "prigioniero", "sconosciuto", "straniero", "servo", "domestico",
        "compagno", "amico", "amica", "anziano", "profeta", "ragazzo", "ragazza",
        "uomo", "donna", "signora", "signore", "fratello", "sorella", "figlio",
        "figlia", "moglie", "marito", "bambino", "uomini", "donne", "bambini",
    }),
    "pt": frozenset({
        "inspetor", "capitão", "doutor", "médico", "sargento", "coronel",
        "major", "professor", "detetive", "oficial", "policial", "prisioneiro",
        "desconhecido", "estranho", "criado", "servo", "companheiro", "amigo",
        "amiga", "ancião", "profeta", "rapaz", "moça", "menino", "menina",
        "homem", "mulher", "dama", "cavalheiro", "irmão", "irmã", "filho",
        "filha", "esposa", "marido", "criança", "homens", "mulheres", "crianças",
    }),
    "nl": frozenset({
        "inspecteur", "kapitein", "dokter", "arts", "sergeant", "kolonel",
        "majoor", "professor", "detective", "officier", "agent", "gevangene",
        "vreemdeling", "dienaar", "bediende", "metgezel", "vriend", "vriendin",
        "oudste", "profeet", "jongen", "meisje", "man", "vrouw", "dame", "heer",
        "broer", "zus", "zoon", "dochter", "echtgenote", "echtgenoot", "kind",
        "mannen", "vrouwen", "kinderen", "vrienden",
    }),
}


def honorifics_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return HONORIFICS_BY_LANG.get(lang, HONORIFICS_BY_LANG["en"])


def title_spellings_for(language: str | None = "en") -> dict[str, str]:
    lang = normalize_language(language)
    return TITLE_SPELLINGS_BY_LANG.get(lang, TITLE_SPELLINGS_BY_LANG["en"])


def articles_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return ARTICLES_BY_LANG.get(lang, ARTICLES_BY_LANG["en"])


def determiners_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return DETERMINERS_BY_LANG.get(lang, DETERMINERS_BY_LANG["en"])


def pronouns_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return PRONOUNS_BY_LANG.get(lang, PRONOUNS_BY_LANG["en"])


def narrator_words_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return NARRATOR_WORDS_BY_LANG.get(lang, NARRATOR_WORDS_BY_LANG["en"])


def narrator_references_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return NARRATOR_REFERENCES_BY_LANG.get(lang, NARRATOR_REFERENCES_BY_LANG["en"])


def generic_tokens_for(language: str | None = "en") -> frozenset[str]:
    lang = normalize_language(language)
    return determiners_for(lang) | GENERIC_ROLES_BY_LANG.get(lang, GENERIC_ROLES_BY_LANG["en"])


ALL_HONORIFICS: frozenset[str] = frozenset().union(*HONORIFICS_BY_LANG.values())
ALL_ARTICLES: frozenset[str] = frozenset().union(*ARTICLES_BY_LANG.values())
ALL_NARRATOR_REFERENCES: frozenset[str] = frozenset().union(*NARRATOR_REFERENCES_BY_LANG.values())


# --- Stopwords & query cues --------------------------------------------------

STOPWORDS_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset("""
        a an the and or but nor of to in on at by for from with as into onto upon about
        is are was were be been being am has have had having do does did this that these
        those it its he him his she her they them their i me my we us our you your
        what who whom whose which when where why how each every one both
        than then there here not no so novel novels book books story stories chapter
    """.split()),
    "fr": frozenset("""
        le la les l un une des du de d au aux et ou mais donc or ni car
        à en dans sur sous par pour avec sans vers chez entre contre
        est sont était étaient être été avoir a ont avait avaient fait font faire
        ce cet cette ces il elle ils elles on nous vous je tu me te se lui leur eux
        mon ma mes ton ta tes son sa ses notre nos votre vos
        qui que quoi dont où quand comment pourquoi quel quelle quels quelles
        ne pas plus très tout tous toute toutes même aussi comme si bien roman livre histoire chapitre
    """.split()),
    "es": frozenset("""
        el la los las un una unos unas y o pero sino ni de del al a en por para con sin
        sobre entre hasta desde hacia es son era eran fue fueron ser estar está están estaba
        haber ha han había tenía tener hace hacer este esta estos estas ese esa esos esas
        él ella ellos ellas yo tú nosotros vosotros me te se nos le les lo
        mi mis tu tus su sus nuestro nuestra qué quién quiénes cuál cuáles cuándo dónde cómo porqué
        no más muy todo todos toda todas también como si novela libro historia capítulo
    """.split()),
    "de": frozenset("""
        der die das den dem des ein eine einem einen einer eines und oder aber denn sondern
        von zu zum zur in im an am auf aus bei mit nach seit über unter vor zwischen für gegen ohne
        ist sind war waren sein gewesen hat haben hatte hatten wird werden wurde wurden
        ich du er sie es wir ihr mich mir dich dir ihn ihm uns euch ihnen sich
        mein meine dein deine sein seine ihr ihre unser unsere dieser diese dieses jener jene jenes
        wer was wen wem wessen welcher welche welches wann wo warum wie nicht kein keine noch auch nur sehr
        roman buch bücher geschichte kapitel
    """.split()),
    "it": frozenset("""
        il lo la l i gli le un uno una e o ma però né di del della delle degli dei a al alla
        in nel nella da dal con su per tra fra è sono era erano essere stato ha hanno aveva avere
        questo questa questi queste quello quella quelli quelle io tu lui lei noi voi loro
        mi ti si ci vi gli mio mia tuo tua suo sua nostro nostra
        che chi cui quale quali quando dove come perché non più molto tutto tutti tutta tutte
        anche come se romanzo libro storia capitolo
    """.split()),
    "pt": frozenset("""
        o a os as um uma uns umas e ou mas porém nem de do da dos das em no na nos nas
        por pelo pela para com sem sobre entre até desde é são era eram foi foram ser
        está estão estava estar tem têm tinha ter faz fazer este esta estes estas esse essa
        eu tu ele ela nós vós eles elas você vocês me te se nos lhe lhes
        meu minha teu tua seu sua nosso nossa que quem qual quais quando onde como porque
        não mais muito todo todos toda todas também como se romance livro história capítulo
    """.split()),
    "nl": frozenset("""
        de het een en of maar want dus van te in op aan bij voor uit met door over onder naar tot
        is zijn was waren worden werd heeft hebben had hadden kan kunnen zal zullen
        ik jij je u hij zij ze wij we jullie mij me jou hem haar ons hen hun zich
        mijn jouw zijn haar onze deze dit die dat wie wat welke wanneer waar waarom hoe
        niet geen nog ook wel meer zeer alle alles als roman boek verhaal hoofdstuk
    """.split()),
}

ALL_STOPWORDS: frozenset[str] = frozenset().union(*STOPWORDS_BY_LANG.values())

PREDICATE_CUES_BY_LANG: dict[str, dict[str, tuple[str, ...]]] = {
    "en": {
        "KILLS": ("kill", "slay", "slew", "slain", "murder", "dead", "death", "die", "died",
                  "destroy", "assassin", "execut"),
        "LOVES": ("love", "lover", "marr", "wife", "husband", "court", "romanc", "sweetheart"),
        "OPPOSES": ("oppos", "enem", "fight", "fought", "battle", "confront", "against",
                    "rival", "duel", "attack"),
        "MEMBER_OF": ("member", "join", "belong"),
        "ALLEGIANCE_TO": ("serve", "servant", "loyal", "allegian", "sworn", "obey"),
        "POSSESSES": ("own", "possess", "carr", "wield"),
        "BECOMES": ("become", "became", "transform"),
    },
    "fr": {
        "KILLS": ("tué", "tuer", "tue", "meurtr", "assassin", "mort", "mour", "exécut", "détrui"),
        "LOVES": ("aim", "amour", "amant", "mari", "épous", "époux", "femme", "fianç"),
        "OPPOSES": ("oppos", "ennem", "combat", "bataill", "affront", "contre", "rival", "duel", "attaqu"),
        "MEMBER_OF": ("membre", "rejoin", "appartien", "apparten"),
        "ALLEGIANCE_TO": ("serv", "loyal", "fidèl", "allégean", "serment", "obéi"),
        "POSSESSES": ("possèd", "posséd", "porte", "détien", "propriét"),
        "BECOMES": ("devien", "deven", "devenu", "transform"),
    },
    "es": {
        "KILLS": ("mat", "asesin", "muert", "muri", "morir", "destru", "ejecut"),
        "LOVES": ("am", "amor", "amant", "cas", "espos", "marid", "novi"),
        "OPPOSES": ("opon", "enemig", "luch", "batall", "enfrent", "contra", "rival", "duelo", "atac"),
        "MEMBER_OF": ("miembr", "unir", "unió", "pertenec"),
        "ALLEGIANCE_TO": ("sirv", "serv", "leal", "fiel", "jur", "obedec"),
        "POSSESSES": ("pose", "dueñ", "llev", "empuñ"),
        "BECOMES": ("convirt", "convert", "transform", "llegó"),
    },
    "de": {
        "KILLS": ("töt", "toet", "ermord", "mord", "tot", "tod", "sterb", "starb", "vernicht", "hinricht"),
        "LOVES": ("lieb", "geliebt", "heirat", "ehe", "gatt", "verlob"),
        "OPPOSES": ("gegner", "feind", "kämpf", "kampf", "schlacht", "gegen", "rival", "duell", "angriff", "angreif"),
        "MEMBER_OF": ("mitglied", "beitret", "gehört", "angehör"),
        "ALLEGIANCE_TO": ("dien", "treu", "loyal", "geschwor", "gehorch"),
        "POSSESSES": ("besitz", "besaß", "trägt", "führ"),
        "BECOMES": ("wird", "wurde", "geword", "verwandl"),
    },
    "it": {
        "KILLS": ("uccid", "uccis", "assassin", "mort", "mor", "distrugg", "giustizi"),
        "LOVES": ("am", "amor", "amant", "spos", "mogli", "marit", "fidanz"),
        "OPPOSES": ("oppon", "nemic", "combatt", "battagl", "affront", "contro", "rival", "duell", "attacc"),
        "MEMBER_OF": ("membr", "unisc", "apparten"),
        "ALLEGIANCE_TO": ("serv", "leal", "fedel", "giur", "obbed"),
        "POSSESSES": ("possied", "possed", "port", "impugn"),
        "BECOMES": ("divent", "diven", "trasform"),
    },
    "pt": {
        "KILLS": ("mat", "assassin", "mort", "morr", "destru", "execut"),
        "LOVES": ("am", "amor", "amant", "cas", "espos", "marid", "noiv"),
        "OPPOSES": ("opõ", "inimig", "lut", "batalh", "enfrent", "contra", "rival", "duel", "atac"),
        "MEMBER_OF": ("membr", "junt", "pertenc"),
        "ALLEGIANCE_TO": ("serv", "leal", "fiel", "jur", "obedec"),
        "POSSESSES": ("possu", "don", "carreg", "empunh"),
        "BECOMES": ("torn", "transform", "vira"),
    },
    "nl": {
        "KILLS": ("dood", "vermoord", "moord", "sterf", "stierf", "vernietig", "executeer"),
        "LOVES": ("lief", "houdt", "trouw", "vrouw", "echtgen", "verloof"),
        "OPPOSES": ("vijand", "vecht", "vocht", "strijd", "tegen", "rivaal", "duel", "aanval"),
        "MEMBER_OF": ("lid", "aansluit", "behoort"),
        "ALLEGIANCE_TO": ("dien", "trouw", "loyaal", "gezwor", "gehoorzam"),
        "POSSESSES": ("bezit", "bezat", "draag", "hanteer"),
        "BECOMES": ("wordt", "werd", "verander"),
    },
}

# --- Writer context words & flashbacks (lore/query/write.py) -----------------

CONTEXT_WORDS_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset("""he she they it his her their its him them hers theirs
        this that these those
        then later afterwards afterward also still but however meanwhile there
        thereafter subsequently""".split()),
    "fr": frozenset("""il elle ils elles lui eux son sa ses leur leurs
        ce cet cette ces cela ceci
        puis ensuite alors après plus tard aussi encore mais cependant toutefois
        pendant pourtant là ensuite""".split()),
    "es": frozenset("""él ella ellos ellas su sus
        este esta estos estas ese esa esos esas esto eso
        luego después entonces además también pero sin embargo mientras allí""".split()),
    "de": frozenset("""er sie es ihm ihn ihr ihnen sein seine ihr ihre
        dieser diese dieses jener jene jenes
        dann danach später auch noch aber jedoch allerdings inzwischen dort""".split()),
    "it": frozenset("""lui lei egli ella essi esse loro suo sua suoi sue
        questo questa questi queste quello quella
        poi dopo allora inoltre anche ma tuttavia però intanto lì""".split()),
    "pt": frozenset("""ele ela eles elas seu sua seus suas
        este esta estes estas esse essa isso isto
        depois então também ainda mas porém contudo entretanto ali lá""".split()),
    "nl": frozenset("""hij zij ze hem haar hun zijn
        deze dit die dat
        toen daarna later ook nog maar echter intussen daar""".split()),
}

EXISTENTIAL_BY_LANG: dict[str, frozenset[str]] = {
    "en": frozenset("""is are was were be been being has have had will would
        may might must can could seems seemed seem appears appeared""".split()),
}

FLASHBACK_PATTERNS_BY_LANG: dict[str, re.Pattern[str]] = {
    "en": re.compile(
        r"\b(?:earlier|before\s+(?:that|this|then)|beforehand|previously|prior\s+to\s+(?:that|this)"
        r"|had\s+(?:(?:not|never|already|once|long|just|first|recently|since)\s+)?"
        r"(?:[a-z]+(?:ed|en|wn)|been|come|gone|made|said|told|heard|done|had|run|won|sat|stood"
        r"|held|led|fed|read|met|left|lost|kept|felt|thought|brought|bought|caught|taught|found"
        r"|got|begun|become|sent|spent|built|meant|put|set|shut|let|cut|hit|struck|fought|sought"
        r"|sold|paid|laid|slept|wept|swept|crept|dealt|knelt|lit|sung|rung|drunk|swum|flung"
        r"|clung|hung|spun|stuck|won|wound|ground|bound))\b", re.I,
    ),
    "fr": re.compile(
        r"\b(?:plus\s+tôt|auparavant|précédemment|avant\s+cela|déjà\s+avant"
        r"|(?:avait|avaient|était|étaient)\s+(?:déjà\s+|auparavant\s+|autrefois\s+)?\w+(?:é|ée|és|ées|i|ie|is|ies|u|ue|us|ues|t|s))\b",
        re.I,
    ),
    "es": re.compile(
        r"\b(?:antes\s+de\s+(?:eso|esto)|anteriormente|previamente|más\s+temprano"
        r"|había[n]?\s+(?:ya\s+)?\w+(?:ado|ido|to|so|cho))\b",
        re.I,
    ),
    "de": re.compile(
        r"\b(?:zuvor|vorher|früher|davor|bereits\s+zuvor"
        r"|(?:hatte[n]?|war(?:en)?)\s+(?:bereits\s+|schon\s+|zuvor\s+)?)\b",
        re.I,
    ),
    "it": re.compile(
        r"\b(?:in\s+precedenza|prima\s+di\s+(?:allora|ciò|questo)|precedentemente"
        r"|(?:aveva(?:no)?|era(?:no)?)\s+(?:già\s+)?\w+(?:ato|ata|ati|ate|ito|ita|iti|ite|uto|uta|uti|ute))\b",
        re.I,
    ),
    "pt": re.compile(
        r"\b(?:anteriormente|antes\s+disso|previamente|mais\s+cedo"
        r"|(?:tinha[m]?|havia[m]?)\s+(?:já\s+)?\w+(?:ado|ido))\b",
        re.I,
    ),
    "nl": re.compile(
        r"\b(?:eerder|daarvoor|tevoren|vooraf"
        r"|(?:had(?:den)?|was|waren)\s+(?:al\s+|eerder\s+)?)\b",
        re.I,
    ),
}


# --- Front/back matter & chapter headings (lore/ingest/matter.py, epub.py) ---

CHAPTER_DESIGNATION_WORDS: tuple[str, ...] = (
    # en
    "chapter", "chap.", "part", "book", "section", "letter", "canto", "volume", "vol.", "stave", "act",
    # fr
    "chapitre", "chap", "partie", "livre", "tome", "lettre", "chant", "acte",
    # es
    "capítulo", "capitulo", "parte", "libro", "sección", "seccion", "carta", "canto", "volumen", "acto",
    # de
    "kapitel", "kap.", "teil", "buch", "abschnitt", "brief", "gesang", "band", "akt",
    # it
    "capitolo", "cap.", "parte", "libro", "sezione", "lettera", "canto", "volume", "atto",
    # pt
    "capítulo", "capitulo", "parte", "livro", "seção", "secao", "carta", "canto", "volume", "ato",
    # nl
    "hoofdstuk", "deel", "boek", "sectie", "brief", "zang", "bedrijf",
)

STANDALONE_DESIGNATION_WORDS: tuple[str, ...] = (
    "prologue", "epilogue", "interlude",
    "épilogue", "intermède",
    "prólogo", "prologo", "epílogo", "epilogo", "interludio",
    "prolog", "epilog", "zwischenspiel",
    "proloog", "epiloog", "tussenspel",
)

CHAPTER_LIKE_WORDS: frozenset[str] = frozenset({
    "chapter", "chap.", "letter", "stave", "canto", "prologue",
    "chapitre", "chap", "lettre", "chant",
    "capítulo", "capitulo", "carta", "prólogo", "prologo",
    "kapitel", "kap.", "brief", "gesang", "prolog",
    "capitolo", "cap.", "lettera",
    "hoofdstuk", "proloog",
})

COPYRIGHT_MARKERS_MULTI: tuple[str, ...] = (
    # en
    "all rights reserved",
    "isbn",
    "copyright ©",
    "copyright (c)",
    "this ebook is for the use of anyone anywhere",
    "no part of this publication may be reproduced",
    "no part of this book may be reproduced",
    # fr
    "tous droits réservés",
    "tous droits reserves",
    "dépôt légal",
    "depot legal",
    "aucune partie de cette publication ne peut être reproduite",
    # es
    "todos los derechos reservados",
    "reservados todos los derechos",
    "depósito legal",
    "prohibida la reproducción",
    # de
    "alle rechte vorbehalten",
    "kein teil dieses werkes darf",
    "urheberrechtlich geschützt",
    # it
    "tutti i diritti riservati",
    "è vietata la riproduzione",
    # pt
    "todos os direitos reservados",
    "nenhuma parte desta publicação",
    # nl
    "alle rechten voorbehouden",
    "niets uit deze uitgave mag worden verveelvoudigd",
)

FRONT_TITLES_MULTI: frozenset[str] = frozenset({
    # en
    "contents", "table of contents", "list of illustrations", "illustrations",
    "list of plates", "list of figures", "list of maps", "copyright",
    "copyright page", "dedication", "title page", "half title", "frontispiece",
    "preface", "foreword", "introduction", "prefatory note", "authors note",
    "author s note", "note on the text", "a note on the text", "translators note",
    "translator s note", "translators preface", "translator s preface",
    "editors note", "editor s note", "editors preface", "editor s preface",
    "transcribers note", "transcriber s note", "transcribers notes",
    "transcriber s notes", "acknowledgments", "acknowledgements", "also by",
    "by the same author", "praise", "about this ebook", "about the book",
    # fr
    "table des matières", "table des matieres", "sommaire", "préface", "preface",
    "avant propos", "avertissement", "dédicace", "dedicace", "remerciements",
    "note de l éditeur", "note de l auteur", "note du traducteur",
    "du même auteur", "du meme auteur", "à propos de ce livre", "mentions légales",
    # es
    "índice", "indice", "tabla de contenidos", "contenido", "contenidos",
    "prefacio", "prólogo del autor", "introducción", "introduccion",
    "dedicatoria", "agradecimientos", "nota del autor", "nota del traductor",
    "nota del editor", "créditos", "creditos", "del mismo autor",
    # de
    "inhalt", "inhaltsverzeichnis", "vorwort", "einleitung", "widmung",
    "danksagung", "impressum", "anmerkung des autors", "anmerkung des übersetzers",
    "über dieses buch", "vom selben autor",
    # it
    "indice", "sommario", "prefazione", "introduzione", "dedica",
    "ringraziamenti", "nota dell autore", "nota del traduttore", "nota dell editore",
    "dello stesso autore",
    # pt
    "sumário", "sumario", "índice", "indice", "prefácio", "prefacio",
    "introdução", "introducao", "dedicatória", "dedicatoria", "agradecimentos",
    "nota do autor", "nota do tradutor", "do mesmo autor",
    # nl
    "inhoud", "inhoudsopgave", "voorwoord", "inleiding", "opdracht",
    "dankwoord", "colofon", "van dezelfde auteur",
})

BACK_TITLES_MULTI: frozenset[str] = frozenset({
    # en
    "index", "glossary", "notes", "endnotes", "footnotes", "bibliography",
    "references", "further reading", "afterword", "acknowledgments",
    "acknowledgements", "about the author", "about the authors", "also by",
    "by the same author", "colophon", "copyright", "transcribers note",
    "transcriber s note", "transcribers notes", "transcriber s notes",
    "reading group guide", "discussion questions", "credits", "permissions",
    # fr
    "glossaire", "notes", "notes de fin", "bibliographie", "références",
    "postface", "remerciements", "à propos de l auteur", "biographie",
    "du même auteur", "colophon", "annexe", "annexes", "appendice",
    # es
    "índice", "glosario", "notas", "bibliografía", "referencias", "posfacio",
    "agradecimientos", "sobre el autor", "acerca del autor", "biografía",
    "apéndice", "colofón",
    # de
    "register", "glossar", "anmerkungen", "fußnoten", "bibliografie",
    "literaturverzeichnis", "nachwort", "danksagung", "über den autor",
    "über die autorin", "anhang", "impressum",
    # it
    "indice", "glossario", "note", "bibliografia", "riferimenti", "postfazione",
    "ringraziamenti", "sull autore", "nota biografica", "appendice",
    # pt
    "índice", "glossário", "notas", "bibliografia", "referências", "posfácio",
    "agradecimentos", "sobre o autor", "sobre a autora", "apêndice", "colofão",
    # nl
    "register", "woordenlijst", "noten", "bibliografie", "nawoord",
    "dankwoord", "over de auteur", "bijlage", "colofon",
})

TOC_TITLES_MULTI: frozenset[str] = frozenset({
    "contents", "table of contents", "list of illustrations", "illustrations",
    "list of plates", "list of figures", "list of maps",
    "table des matières", "table des matieres", "sommaire",
    "índice", "indice", "tabla de contenidos", "contenido", "contenidos",
    "inhalt", "inhaltsverzeichnis",
    "sommario",
    "sumário", "sumario",
    "inhoud", "inhoudsopgave",
})

NUMBER_WORDS_MULTI: tuple[str, ...] = (
    # en
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
    "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty",
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "last", "final",
    # fr
    "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
    "premier", "première", "deuxième", "second", "seconde", "troisième", "dernier", "dernière",
    # es
    "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
    "primero", "primera", "segundo", "segunda", "tercero", "tercera", "último", "última",
    # de
    "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
    "erstes", "zweites", "drittes", "letztes",
    # it
    "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci",
    "primo", "prima", "secondo", "seconda", "terzo", "terza", "ultimo", "ultima",
    # pt
    "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez",
    "primeiro", "primeira", "segundo", "segunda", "terceiro", "terceira", "último", "última",
    # nl
    "een", "twee", "drie", "vier", "vijf", "zes", "zeven", "acht", "negen", "tien",
    "eerste", "tweede", "derde", "laatste",
)

SMALL_TITLE_WORDS: frozenset[str] = frozenset({
    # en
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in",
    "into", "nor", "of", "on", "or", "the", "to", "upon", "with",
    # fr
    "de", "du", "des", "le", "la", "les", "un", "une", "et", "ou", "à", "au", "aux", "en", "par", "pour", "sur", "dans",
    # es
    "de", "del", "el", "la", "los", "las", "un", "una", "y", "e", "o", "u", "en", "con", "por", "para", "sin",
    # de
    "der", "die", "das", "des", "dem", "den", "ein", "eine", "und", "oder", "von", "zu", "zum", "zur", "im", "in", "am", "an", "auf", "mit", "für",
    # it
    "di", "del", "della", "dei", "delle", "il", "lo", "la", "i", "gli", "le", "un", "una", "e", "o", "in", "con", "su", "per", "tra", "fra",
    # pt
    "de", "do", "da", "dos", "das", "o", "a", "os", "as", "um", "uma", "e", "ou", "em", "no", "na", "com", "por", "para",
    # nl
    "de", "het", "een", "en", "of", "van", "in", "op", "aan", "met", "voor", "tot", "bij",
})


# --- LLM output-language directives & localized code-written answer lines ----

def answer_language_instruction(language: str | None, *, quote_verbatim: bool = True) -> str:
    """Prompt suffix telling the model which language to write in.

    Returns ``""`` for English (or None) so existing English prompts stay
    byte-identical. For any other language, instructs the model to write all
    prose/claims/labels in that language while keeping quotes verbatim in the
    book's original language.
    """
    code = parse_language_tag(language)
    if not code or code == "en":
        return ""
    name = language_name(code)
    if quote_verbatim:
        return (
            f"\nLanguage requirement: Write all generated text (claims, prose, "
            f"summaries, headings, labels, sub-questions and gaps) in {name}. "
            f"Keep every `quote` copied strictly verbatim in the book's original "
            f"language without translating or altering it.\n"
        )
    return (
        f"\nLanguage requirement: Write all generated text (sub-questions, "
        f"standalone rewrites, headings and labels) in {name}.\n"
    )


def book_language_instruction(language: str | None, *, quote_verbatim: bool = True) -> str:
    """Prompt suffix for book-level artifacts (codex profiles, story beats,
    entity intros) so they are written in the book's own language."""
    code = parse_language_tag(language)
    if not code or code == "en":
        return ""
    name = language_name(code)
    if quote_verbatim:
        return (
            f"\nLanguage requirement: Write the summary, identity lines, "
            f"statements, beats, or introduction in {name} (the book's language). "
            f"Keep every `quote` copied strictly verbatim from the passages.\n"
        )
    return (
        f"\nLanguage requirement: Write the introduction in {name} "
        f"(the book's language).\n"
    )


# Localized code-generated lines emitted inside answers (fallback lines,
# refusal, unanswered lead, reading-position ahead note).
ANSWER_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "refusal": "The loaded books do not contain enough to answer that.",
        "unanswered_lead": "The passages found don't answer:",
        "no_verdict": "The evidence found isn't strong enough for a clear verdict on this.",
        "no_analysis": "The evidence found isn't enough for a clear analysis of this.",
        "no_counter": "The evidence found doesn't support a strong opposing reading.",
        "limits_lead": "The books don't settle:",
        "ahead": (
            "You haven't reached the part of the book that answers this yet. "
            'Tick "Show spoilers for this question" to see it anyway.'
        ),
        "short_answer_heading": "Short answer",
    },
    "fr": {
        "refusal": "Les livres chargés ne contiennent pas assez d'éléments pour répondre à cette question.",
        "unanswered_lead": "Les passages trouvés ne répondent pas à :",
        "no_verdict": "Les éléments trouvés ne suffisent pas pour trancher clairement sur ce point.",
        "no_analysis": "Les éléments trouvés ne suffisent pas pour proposer une analyse claire.",
        "no_counter": "Les éléments trouvés ne soutiennent pas vraiment de lecture opposée.",
        "limits_lead": "Les livres ne tranchent pas sur :",
        "ahead": (
            "Vous n'avez pas encore atteint la partie du livre qui répond à cette question. "
            "Cochez « Afficher les spoilers pour cette question » pour voir la réponse malgré tout."
        ),
        "short_answer_heading": "Réponse courte",
    },
    "es": {
        "refusal": "Los libros cargados no contienen suficiente información para responder a eso.",
        "unanswered_lead": "Los pasajes encontrados no responden a:",
        "no_verdict": "Las pruebas encontradas no son suficientes para un veredicto claro.",
        "no_analysis": "Las pruebas encontradas no son suficientes para un análisis claro.",
        "no_counter": "Las pruebas encontradas no respaldan una lectura opuesta sólida.",
        "limits_lead": "Los libros no aclaran:",
        "ahead": (
            "Todavía no has llegado a la parte del libro que responde a esto. "
            "Marca «Mostrar spoilers para esta pregunta» para verla igualmente."
        ),
        "short_answer_heading": "Respuesta breve",
    },
    "de": {
        "refusal": "Die geladenen Bücher enthalten nicht genügend Informationen, um das zu beantworten.",
        "unanswered_lead": "Die gefundenen Textstellen beantworten nicht:",
        "no_verdict": "Die gefundenen Belege reichen für ein klares Urteil nicht aus.",
        "no_analysis": "Die gefundenen Belege reichen für eine klare Analyse nicht aus.",
        "no_counter": "Die gefundenen Belege stützen keine starke Gegenlesart.",
        "limits_lead": "Die Bücher lassen offen:",
        "ahead": (
            "Du hast die Stelle im Buch, die das beantwortet, noch nicht erreicht. "
            "Aktiviere „Spoiler für diese Frage anzeigen“, um die Antwort trotzdem zu sehen."
        ),
        "short_answer_heading": "Kurzantwort",
    },
    "it": {
        "refusal": "I libri caricati non contengono abbastanza elementi per rispondere.",
        "unanswered_lead": "I passaggi trovati non rispondono a:",
        "no_verdict": "Le prove trovate non bastano per un verdetto chiaro.",
        "no_analysis": "Le prove trovate non bastano per un'analisi chiara.",
        "no_counter": "Le prove trovate non sostengono una forte lettura opposta.",
        "limits_lead": "I libri non chiariscono:",
        "ahead": (
            "Non hai ancora raggiunto la parte del libro che risponde a questa domanda. "
            "Spunta «Mostra spoiler per questa domanda» per vederla comunque."
        ),
        "short_answer_heading": "Risposta breve",
    },
    "pt": {
        "refusal": "Os livros carregados não contêm informação suficiente para responder a isso.",
        "unanswered_lead": "Os trechos encontrados não respondem a:",
        "no_verdict": "As evidências encontradas não são fortes o suficiente para um veredicto claro.",
        "no_analysis": "As evidências encontradas não são suficientes para uma análise clara.",
        "no_counter": "As evidências encontradas não sustentam uma leitura oposta forte.",
        "limits_lead": "Os livros não definem:",
        "ahead": (
            "Você ainda não chegou à parte do livro que responde a isso. "
            "Marque «Mostrar spoilers para esta pergunta» para ver mesmo assim."
        ),
        "short_answer_heading": "Resposta curta",
    },
    "nl": {
        "refusal": "De geladen boeken bevatten niet genoeg informatie om dit te beantwoorden.",
        "unanswered_lead": "De gevonden passages beantwoorden niet:",
        "no_verdict": "Het gevonden bewijs is niet sterk genoeg voor een duidelijk oordeel.",
        "no_analysis": "Het gevonden bewijs is niet voldoende voor een duidelijke analyse.",
        "no_counter": "Het gevonden bewijs ondersteunt geen sterke tegenlezing.",
        "limits_lead": "De boeken laten open:",
        "ahead": (
            "Je hebt het deel van het boek dat dit beantwoordt nog niet bereikt. "
            "Vink ‘Spoilers voor deze vraag tonen’ aan om het toch te zien."
        ),
        "short_answer_heading": "Kort antwoord",
    },
}


def answer_string(key: str, language: str | None = "en") -> str:
    code = normalize_language(language)
    table = ANSWER_STRINGS.get(code) or ANSWER_STRINGS["en"]
    return table.get(key, ANSWER_STRINGS["en"][key])
