"""Surface-name normalization — where most false merges are won or lost.

Deliberately conservative: it strips the decorations that make one
character look like two (honorifics, possessives, punctuation, a leading
article) and nothing else. Honors the invariant: for input containing at least
one word character, never returns an empty string; for punctuation-only or
blank input, legitimately yields "" (callers skip such mentions).

Honorifics are stripped only when LEADING a name (a title prefix), never
mid-name, to avoid fusing unrelated characters: "King" and "Prince" are
common surnames and must survive in "Larry King" or "Martin Luther King".
"""
from __future__ import annotations

import hashlib
import re

from lore.resolve.titles import (
    TITLE_WORDS, _tokens, leading_title_names, split_titles, titles_conflict,
)

# Every title of lore/resolve/titles.py (English, French, Italian, Spanish,
# German; civil, noble and office) except the single letter "M".
HONORIFICS = TITLE_WORDS
_ARTICLES = frozenset({"the", "a", "an"})
_POSSESSIVE = re.compile(r"'s\b")
_NON_WORD = re.compile(r"[^\w\s]")


def normalize_name(name: str) -> str:
    """The name without its possessive, punctuation, leading article and
    leading titles (`split_titles`); never empty for a name with a word in it
    (a name that is nothing but titles keeps them)."""
    titles, rest, before = split_titles(name)
    if rest:
        return " ".join(rest)
    if before:
        return " ".join(before)
    return " ".join(_tokens(name))


def leading_titles(name: str) -> frozenset[str]:
    """The canonical titles `normalize_name` strips from the front of a surface
    form, for `titles_conflict`. Empty for a name that is nothing but a title
    ("the Captain"): there the title IS the name."""
    return leading_title_names(name)


def match_name(name: str) -> str:
    """The key the resolver COMPARES names by. Titles are stripped by
    `normalize_name` already; kept as the one name for that key."""
    return normalize_name(name)


def entity_id(normalized_name: str, kind: str) -> str:
    digest = hashlib.sha256(f"{normalized_name}|{kind}".encode()).hexdigest()
    return f"e{digest[:12]}"
