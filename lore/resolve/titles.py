"""A model of personal titles, in several languages, and of when two sets of
titles can belong to one person.

A title says three things a surname does not: the person's GENDER, for a
woman whether she is MARRIED, and the KIND of title it is — civil (Mr.,
Madame), noble (Baron, Comtesse) or an office (Captain, Doctor, Abbé). Two
surface forms of one family name ("Baron Danglars", "Madame la Baronne
Danglars", "Mademoiselle Danglars") are one person only when their titles are
COMPATIBLE (`titles_conflict`), and a title never has to be spelled the same
way to be compatible: Baron and M. are both a man, so "Baron Danglars" and
"M. Danglars" are one person, as "Baroness" and "Madame" are.

Nothing here knows a book. Titles are recognised only LEADING a name (a
title prefix), so "King", "Prince" and "Count" survive as surnames in "Larry
King". The one single-letter title, "M.", is a title only when written with
its dot before a capitalised name (see `_M_DOT`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Title:
    canonical: str
    gender: str | None          # "m", "f" or None (not known from the title)
    married: bool | None        # for a woman: True married, False unmarried
    kind: str                   # "civil" | "noble" | "office"
    rank: str | None = None     # a noble rank or an office; None for civil


def _t(canonical, gender, married, kind, rank, *spellings):
    return Title(canonical, gender, married, kind, rank), spellings


_DEFS = [
    # Civil: a man, a married woman, an unmarried woman, a woman of unknown state.
    _t("mr", "m", None, "civil", None, "mr", "m", "monsieur", "mons", "messire",
       "signor", "signore", "sig", "señor", "senor", "sr", "herr", "hr", "messieurs"),
    _t("mrs", "f", True, "civil", None, "mrs", "mme", "madame", "signora", "sra",
       "señora", "senora", "frau"),
    _t("miss", "f", False, "civil", None, "miss", "mlle", "mademoiselle", "signorina",
       "señorita", "senorita", "srta", "fräulein", "fraulein"),
    _t("ms", "f", None, "civil", None, "ms"),
    _t("madam", "f", None, "civil", None, "madam"),
    _t("don", "m", None, "civil", None, "don"),
    _t("doña", "f", None, "civil", None, "doña", "dona"),
    # Noble: a rank, with its man's and woman's forms.
    _t("baron", "m", None, "noble", "baron", "baron", "freiherr"),
    _t("baroness", "f", True, "noble", "baron", "baroness", "baronne", "baronin"),
    _t("count", "m", None, "noble", "count", "count", "comte", "conte", "graf", "conde"),
    _t("countess", "f", True, "noble", "count", "countess", "comtesse", "contessa",
       "gräfin", "grafin", "condesa"),
    _t("viscount", "m", None, "noble", "viscount", "viscount", "vicomte", "visconte",
       "vizconde"),
    _t("viscountess", "f", True, "noble", "viscount", "viscountess", "vicomtesse",
       "viscontessa"),
    _t("marquis", "m", None, "noble", "marquis", "marquis", "marquess", "marchese",
       "marqués", "marques"),
    _t("marchioness", "f", True, "noble", "marquis", "marchioness", "marquise",
       "marchesa"),
    _t("duke", "m", None, "noble", "duke", "duke", "duc", "duca", "herzog", "duque"),
    _t("duchess", "f", True, "noble", "duke", "duchess", "duchesse", "duchessa",
       "herzogin", "duquesa"),
    _t("prince", "m", None, "noble", "prince", "prince", "principe", "príncipe", "fürst",
       "furst"),
    _t("princess", "f", None, "noble", "prince", "princess", "princesse", "principessa",
       "prinzessin", "fürstin"),
    _t("king", "m", None, "noble", "king", "king"),
    _t("queen", "f", None, "noble", "king", "queen"),
    _t("lord", "m", None, "noble", "lord", "lord"),
    _t("lady", "f", None, "noble", "lord", "lady"),
    _t("sir", "m", None, "noble", "knight", "sir"),
    _t("dame", "f", None, "noble", "knight", "dame"),
    # Offices: two different offices are two people ("Captain" and "Major" X).
    _t("captain", None, None, "office", "captain", "captain", "capt", "capitaine",
       "capitano", "capitán", "kapitän"),
    _t("major", None, None, "office", "major", "major"),
    _t("colonel", None, None, "office", "colonel", "colonel", "col", "colonnello"),
    _t("general", None, None, "office", "general", "general"),
    _t("lieutenant", None, None, "office", "lieutenant", "lieutenant", "lieut", "lt",
       "leutnant"),
    _t("sergeant", None, None, "office", "sergeant", "sergeant", "sgt", "serjeant"),
    _t("admiral", None, None, "office", "admiral", "admiral"),
    _t("doctor", None, None, "office", "doctor", "doctor", "dr", "dottore", "doktor"),
    _t("abbé", None, None, "office", "abbé", "abbé", "abbe"),
    _t("father", "m", None, "office", "father", "father"),
    _t("mother", "f", None, "office", "mother", "mother"),
    _t("uncle", "m", None, "office", "uncle", "uncle"),
    _t("aunt", "f", None, "office", "aunt", "aunt"),
    _t("reverend", None, None, "office", "reverend", "reverend", "rev"),
    _t("professor", None, None, "office", "professor", "professor", "prof"),
    _t("judge", None, None, "office", "judge", "judge"),
    _t("saint", None, None, "office", "saint", "saint", "st"),
]

TITLES: dict[str, Title] = {title.canonical: title for title, _ in _DEFS}
SPELLINGS: dict[str, str] = {
    spelling: title.canonical for title, spellings in _DEFS for spelling in spellings}
SPELLINGS.update({title.canonical: title.canonical for title in TITLES.values()})

# Every title word `normalize_name` strips when LEADING, except the letter "m".
TITLE_WORDS = frozenset(w for w in SPELLINGS if w != "m")
# Titles that are surnames or place names as often as titles in a pair like
# "King and Queen" or "Saint Peter and Saint Paul"; never a compound's second half.
_PROTECTED_IN_PAIRS = frozenset({"king", "queen", "prince", "princess", "saint"})

# A leading article the title takes with it: "Madame la Baronne", "M. le Comte".
_TITLE_ARTICLES = frozenset({"la", "le", "il", "lo", "les"})
_ARTICLES = frozenset({"the", "a", "an"})
_POSSESSIVE = re.compile(r"['’]s\b")
_NON_WORD = re.compile(r"[^\w\s]")

# The single-letter title. "M" is a title ONLY as "M." (with its dot) directly
# before a capitalised name, or before a particle and one ("M. de Vole",
# "M. le Comte"), read on the RAW name because normalizing drops the dot and
# the case. Without the dot ("M Smith") or before a lowercase word it is an
# initial and is kept. "M. Smith" is genuinely ambiguous between a Frenchman
# and a man whose given name starts with M, and is read as the title: the
# title costs a merge only when its gender conflicts, and English prose
# writes an initial before a given name as well ("M. Edward Smith" keeps its
# "edward").
_M_DOT = re.compile(
    r"^\s*(?:(?:the|a|an)\s+)?M\.\s*(?:(?:de|du|des|d'|d’|le|la|van|von|di|da)\s*)?"
    r"[A-ZÀ-Þ]")


def _tokens(name: str) -> list[str]:
    return _NON_WORD.sub(" ", _POSSESSIVE.sub("", name.casefold())).split()


def is_title_token(token: str, position: int, raw: str) -> bool:
    if token in TITLE_WORDS:
        return True
    return token == "m" and position == 0 and bool(_M_DOT.match(raw))


def split_titles(name: str) -> tuple[tuple[Title, ...], list[str], list[str]]:
    """(titles, rest, before): the leading titles of `name`, the tokens after
    them, and the tokens before any title (articles stripped).

    A French or Italian article between titles, or before the first, belongs
    to the title ("Madame la Baronne Danglars", "La Baronne"): it is skipped
    only when a title follows it, so "La Carconte" and "Le Blanc" keep it."""
    tokens = _tokens(name)
    while tokens and tokens[0] in _ARTICLES:
        tokens = tokens[1:]
    before = tokens[:]
    found: list[Title] = []
    position = 0
    while tokens:
        if tokens[0] in _TITLE_ARTICLES and len(tokens) > 1 \
                and is_title_token(tokens[1], position + 1, name):
            tokens = tokens[1:]
            position += 1
            continue
        if not is_title_token(tokens[0], position, name):
            break
        found.append(TITLES[SPELLINGS[tokens[0]]])
        tokens = tokens[1:]
        position += 1
    return tuple(found), tokens, before


def leading_title_names(name: str) -> frozenset[str]:
    """Canonical names of the titles leading `name`; empty when the name is
    nothing but titles (then the title IS the name)."""
    found, rest, _ = split_titles(name)
    return frozenset(t.canonical for t in found) if rest else frozenset()


def titles_conflict(left: Iterable[str], right: Iterable[str]) -> bool:
    """Whether two sets of canonical titles rule out one person.

    Conflict when: the genders differ (M. and Madame); both are women and one
    is married, the other not (mother and daughter); both hold offices and
    the offices differ (Captain and Major); one holds an office and the
    other only a civil or noble title (Major and Mr. Sholto: a father and a
    son); both hold noble ranks and the ranks differ (Count and Vicomte: a
    father and a son). Civil and noble titles of one gender are compatible
    (Baron = M.), and a name with no title conflicts with nothing."""
    a = [TITLES[t] for t in left if t in TITLES]
    b = [TITLES[t] for t in right if t in TITLES]
    if not a or not b:
        return False
    if {t.gender for t in a if t.gender} and {t.gender for t in b if t.gender} \
            and {t.gender for t in a if t.gender}.isdisjoint(
                {t.gender for t in b if t.gender}):
        return True
    ma = {t.married for t in a if t.gender == "f" and t.married is not None}
    mb = {t.married for t in b if t.gender == "f" and t.married is not None}
    if ma and mb and ma.isdisjoint(mb):
        return True
    for kind in ("office", "noble"):
        ra = {t.rank for t in a if t.kind == kind}
        rb = {t.rank for t in b if t.kind == kind}
        if ra and rb and ra.isdisjoint(rb):
            return True
    oa, ob = any(t.kind == "office" for t in a), any(t.kind == "office" for t in b)
    return oa != ob


# "X and Mme Y", "M. and Madame Danglars", "Mr. and Mrs. Smith": two people
# named in one breath. Recognised by a coordinator directly followed by a
# (non-protected) title, with something before it.
_COORDINATORS = frozenset({"and", "&", "et"})


def is_compound_person(name: str) -> bool:
    raw = name.replace("&", " and ")
    tokens = _tokens(raw)
    for i in range(1, len(tokens) - 1):
        if tokens[i] not in _COORDINATORS:
            continue
        j = i + 1
        if tokens[j] in _TITLE_ARTICLES and j + 1 < len(tokens):
            j += 1
        nxt = tokens[j]
        if nxt in TITLE_WORDS and SPELLINGS[nxt] not in _PROTECTED_IN_PAIRS:
            return True
    return False


_NEE = re.compile(r"[\s,(]+(?:née|nee|born|geb\.|née)\s+(?P<maiden>[^)]+?)\s*\)?\s*$",
                  re.IGNORECASE)


def split_maiden(name: str) -> tuple[str, str] | None:
    """("Baronne Danglars", "Hermine de Servieux") for "Baronne Danglars, née
    Hermine de Servieux"; None when the name carries no such clause. The
    head is the person's name; the clause only names her before marriage."""
    found = _NEE.search(name)
    if found is None:
        return None
    head = name[:found.start()].strip(" ,")
    maiden = found.group("maiden").strip()
    return (head, maiden) if head and maiden else None


def title_class(canonicals: Iterable[str]) -> frozenset[tuple[str | None, bool | None]]:
    """The (gender, married) classes of a set of titles: the part of a title
    that tells the members of one family apart. A baron and an M. are one
    class (male), a baroness and a madame one (married woman), a
    mademoiselle another. Titles with neither gender nor marital state
    (Captain) have no class."""
    return frozenset((t.gender, t.married) for c in canonicals
                     if (t := TITLES.get(c)) and (t.gender or t.married is not None))


def classes_overlap(left: Iterable[tuple[str | None, bool | None]],
                    right: Iterable[tuple[str | None, bool | None]]) -> bool:
    """Whether two title classes share a member. A class with an unknown
    marital state (Ms., Lady, "the Baroness" in a text that never says) is
    compatible with the married or unmarried class of the same gender."""
    right = list(right)
    for gender, married in left:
        for g2, m2 in right:
            if gender == g2 and (married == m2 or married is None or m2 is None):
                return True
    return False
