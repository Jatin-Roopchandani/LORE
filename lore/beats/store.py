"""Story beats in SQLite: save per chapter part, load by entity, relink.

A beat stores entity *names*; `relink` maps them to the current entity ids
(aliases and merged stubs included) so beats follow resolver changes.
"""
from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from typing import Protocol, Sequence

from lore.resolve.normalize import match_name
from lore.resolve.titles import leading_title_names, titles_conflict

KINDS = ("action", "decision", "feeling", "treatment", "change")


@dataclass(frozen=True)
class Beat:
    """One quote-anchored moment. `entities[0]` is the subject; `entity_ids`
    is parallel to `entities` ('' where a name is not linked), filled on load.
    """
    id: str
    book_id: str
    chapter_seq: int
    chunk_id: str
    entities: tuple[str, ...]
    kind: str
    text: str
    quote: str
    entity_ids: tuple[str, ...] = ()


class _Kuzu(Protocol):
    def execute(self, cypher: str, params: dict | None = None): ...


def beat_id(book_id: str, chapter_seq: int, entities: Sequence[str],
            quote: str) -> str:
    key = "\x1f".join([book_id, str(chapter_seq), "\x1e".join(entities), quote])
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def save_beats(conn: sqlite3.Connection, book_id: str, chapter: int, part: int,
               beats: Sequence[Beat]) -> None:
    """Replace this (book, chapter, part)'s beats with `beats`. Idempotent.

    Entity links already made by `relink` survive a rewrite of the same beat
    (a resume re-saves cached parts), so a run killed before its closing
    relink never leaves beats unlinked."""
    with conn:
        linked = {(r[0], r[1]): r[2] for r in conn.execute(
            "SELECT beat_id, position, entity_id FROM beat_entities WHERE beat_id IN"
            " (SELECT id FROM beats WHERE book_id=? AND chapter_seq=? AND part=?)",
            (book_id, chapter, part))}
        conn.execute(
            "DELETE FROM beat_entities WHERE beat_id IN (SELECT id FROM beats"
            " WHERE book_id=? AND chapter_seq=? AND part=?)",
            (book_id, chapter, part))
        conn.execute(
            "DELETE FROM beats WHERE book_id=? AND chapter_seq=? AND part=?",
            (book_id, chapter, part))
        for b in beats:
            conn.execute(
                "INSERT OR REPLACE INTO beats (id, book_id, chapter_seq, part,"
                " chunk_id, kind, text, quote) VALUES (?,?,?,?,?,?,?,?)",
                (b.id, book_id, chapter, part, b.chunk_id, b.kind, b.text,
                 b.quote))
            conn.execute("DELETE FROM beat_entities WHERE beat_id=?", (b.id,))
            conn.executemany(
                "INSERT INTO beat_entities (beat_id, position, name, entity_id)"
                " VALUES (?,?,?,?)",
                [(b.id, i, n, linked.get((b.id, i))) for i, n in enumerate(b.entities)])


def beats_for_entities(conn: sqlite3.Connection,
                       entity_ids: Sequence[str]) -> list[Beat]:
    """Every beat involving any of these entities, once each, in chapter order
    within a book (books ordered by id; callers re-order with
    `position.order_passages`)."""
    ids = sorted(set(entity_ids))
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT b.id, b.book_id, b.chapter_seq, b.chunk_id, b.kind, b.text,"
        f" b.quote FROM beats b WHERE b.id IN (SELECT beat_id FROM"
        f" beat_entities WHERE entity_id IN ({marks}))"
        f" ORDER BY b.book_id, b.chapter_seq, b.part, length(b.chunk_id), b.chunk_id, b.id", ids).fetchall()
    return _loaded(conn, rows)


def beats_for_books(conn: sqlite3.Connection, book_ids: Sequence[str]) -> list[Beat]:
    """Every beat of these books, in chapter order within a book (books ordered
    by id; callers re-order with `position.order_passages`)."""
    ids = sorted(set(book_ids))
    if not ids:
        return []
    rows = []
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        rows += conn.execute(
            "SELECT id, book_id, chapter_seq, chunk_id, kind, text, quote FROM beats"
            f" WHERE book_id IN ({','.join('?' * len(chunk))})"
            " ORDER BY book_id, chapter_seq, part, length(chunk_id), chunk_id, id", chunk).fetchall()
    return _loaded(conn, rows)


def _loaded(conn: sqlite3.Connection, rows: Sequence) -> list[Beat]:
    """Beats from (id, book_id, chapter_seq, chunk_id, kind, text, quote) rows,
    with their entities: one query for every beat's entities, not one per beat."""
    ents_of: dict[str, list[tuple[str, str | None]]] = {}
    beat_ids = [r[0] for r in rows]
    for start in range(0, len(beat_ids), 500):
        chunk = beat_ids[start:start + 500]
        for beat_id, name, entity_id in conn.execute(
                "SELECT beat_id, name, entity_id FROM beat_entities WHERE beat_id IN"
                f" ({','.join('?' * len(chunk))}) ORDER BY beat_id, position", chunk):
            ents_of.setdefault(beat_id, []).append((name, entity_id))
    out: list[Beat] = []
    for r in rows:
        ents = ents_of.get(r[0], [])
        out.append(Beat(
            id=r[0], book_id=r[1], chapter_seq=r[2], chunk_id=r[3], kind=r[4],
            text=r[5], quote=r[6], entities=tuple(e[0] for e in ents),
            entity_ids=tuple(e[1] or "" for e in ents)))
    return out


def count(conn: sqlite3.Connection, book_id: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM beats WHERE book_id=?",
                        (book_id,)).fetchone()[0]


def _name_map(kuzu: _Kuzu) -> dict[str, str]:
    """lower-cased name or alias -> canonical entity id."""
    stubs = {a: c for a, c in kuzu.execute(
        "MATCH (a:Entity)-[:ALIAS_OF]->(c:Entity) RETURN a.id, c.id")}
    rows = list(kuzu.execute(
        "MATCH (e:Entity) RETURN e.id, e.name, e.aliases"))
    mapping: dict[str, str] = {}
    # Own names first, then aliases, so a primary name wins a clash.
    for pass_names in (True, False):
        for eid, name, aliases in sorted(rows, key=lambda r: r[0]):
            forms = [name] if pass_names else list(aliases or [])
            for form in forms:
                if form:
                    mapping.setdefault(form.strip().lower(),
                                       stubs.get(eid, eid))
                    # The name as the resolver matches it: titles stripped ("M. de
                    # Monte Cristo" is "Monte Cristo"), under the name's own kind.
                    mapping.setdefault(("match", match_name(form)), []).append(
                        (stubs.get(eid, eid), leading_title_names(form)))
    return mapping


def _linked(mapping: dict, name: str) -> str | None:
    """The entity a beat's name is: an exact name or alias, else the one entity
    that has the name once titles are stripped and whose own titles do not
    conflict with the name's ("Madame Danglars" is not "M. Danglars")."""
    exact = mapping.get(name.strip().lower())
    if exact:
        return exact
    titles = leading_title_names(name)
    fits = {eid for eid, mine in mapping.get(("match", match_name(name)), ())
            if not titles_conflict(mine, titles)}
    return next(iter(fits)) if len(fits) == 1 else None


def relink(conn: sqlite3.Connection, kuzu: _Kuzu) -> int:
    """Point every beat's entity names at the current entity ids. Returns the
    number of rows whose id changed. A name nothing matches becomes NULL."""
    mapping = _name_map(kuzu)
    rows = conn.execute("SELECT DISTINCT name, entity_id FROM beat_entities").fetchall()
    changed = 0
    with conn:
        for name, current in rows:
            new = _linked(mapping, name)
            if new != current:
                changed += conn.execute(
                    "UPDATE beat_entities SET entity_id=? WHERE name=?",
                    (new, name)).rowcount
    return changed
