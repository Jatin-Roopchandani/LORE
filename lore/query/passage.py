"""A question asked about a passage the reader selected.

The reader app puts the selected passage in front of the question
("About this passage (Ch 3 of Title): "quote" -- question"). The passage and the
scene around it are what the question is about, so they are the primary evidence
of every part of the answer: found among the passages nearest the question,
brought in whole with the passages either side of them, and ranked first.

Nothing here knows any book or question.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Iterable, Mapping, Sequence

_ABOUT = re.compile(r"^\s*About this passage \([^)]*\):\s*\"(?P<quote>.+?)\"\s*[\u2014\u2013-]+\s*"
                    r"(?P<ask>.+?)\s*$", re.S)
_WORD = re.compile(r"[^\W\d_][\w'\u2019]*")
# A passage holds the quote when this share of the quote's words is in it.
HOLDS = 0.7
# Passages either side of the one that holds the quote: the scene it is in.
SCENE_WIDTH = 1


def passage_quote(question: str) -> str | None:
    """The quoted passage a question is about, or None when it is not about one."""
    found = _ABOUT.match(question or "")
    return " ".join(found["quote"].split()) if found else None


# A question that reaches past the passage: about the whole story, not what is here.
_WIDER = re.compile(r"\b(?:overall|throughout|whole|entire|ever|later|eventually|end(?:s|ed)?|"
                    r"story|book|novel|arc|always|change[sd]?)\b", re.I)


def reaches_beyond(question: str) -> bool:
    """Whether the question asked about the passage reaches past it (the whole
    story, what happens later); a question that does not stays in the passage's
    chapter when it is asked for a focused answer."""
    found = _ABOUT.match(question or "")
    return bool(found and _WIDER.search(found["ask"]))


def in_chapters(scene_chunks: Iterable[tuple[str, str, int]],
                items: Iterable, chapter_of) -> list:
    """`items` kept to the chapters the scene is in; `chapter_of(item)` is its
    (book id, chapter)."""
    chapters = {(book, chapter) for _, book, chapter in scene_chunks}
    return [i for i in items if chapter_of(i) in chapters]


def _words(text: str) -> set[str]:
    return {w.casefold() for w in _WORD.findall(text or "")}


def holding(rows: Iterable[Mapping], quote: str) -> str | None:
    """The id of the row (a nearest passage: chunk_id, text) that holds most of the
    quote, when one holds at least HOLDS of its words."""
    words = _words(quote)
    best, share = None, HOLDS
    for row in rows:
        mine = len(words & _words(str(row.get("text", "")))) / len(words) if words else 0.0
        if mine >= share:
            best, share = str(row["chunk_id"]), mine
    return best


def scene(conn: sqlite3.Connection, rows: Iterable[Mapping], quote: str,
          width: int = SCENE_WIDTH) -> list[tuple[str, str, int]]:
    """(chunk id, book id, chapter) of the passage that holds `quote` and the
    `width` passages either side of it in its chapter; empty when none holds it."""
    chunk = holding(rows, quote)
    if chunk is None:
        return []
    head, _, seq = chunk.rpartition(":")
    ids = [chunk]
    if head and seq.isdigit():
        n = int(seq)
        ids = [f"{head}:{k}" for k in range(max(0, n - width), n + width + 1)]
    marks = ",".join("?" * len(ids))
    found = {str(i): (str(b), int(c)) for i, b, c in conn.execute(
        f"SELECT id, book_id, chapter_seq FROM chunks WHERE id IN ({marks})", ids)}
    return [(i, *found[i]) for i in ids if i in found]


def ranked_first(score_lists: Sequence[dict[str, float]],
                 chunks: Iterable[str]) -> list[dict[str, float]]:
    """The score lists with `chunks` above every other passage in each."""
    chunks = list(chunks)
    out = []
    for scores in score_lists:
        top = max(scores.values(), default=0.0) + 1.0
        out.append({**scores, **{c: top for c in chunks}})
    return out
