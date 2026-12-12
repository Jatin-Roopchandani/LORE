"""Count likely "one person, several nodes" splits in a LORE graph, per book.

    PYTHONPATH=. python evals/title_splits.py LIB_DIR [--examples N] [--surname S]

Read-only. For each book, over its non-stub Character nodes (a node that is
not the source of an ALIAS_OF edge), nodes that share a SURNAME token (the
last word of the normalized name) and whose titles are compatible
(`lore.resolve.titles.titles_conflict`) are a likely split: they could be one
person. Groups are the connected components of that relation; a group of n
nodes is n-1 excess nodes. Also counted: nodes whose own names and aliases
carry titles that conflict (a man's title inside a woman's node).

A surname borne by two real people with no titles (two brothers, a mother and
son) also counts, so the figure is an upper bound to compare before/after
a change, not a measure of error.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import kuzu

from lore.resolve.normalize import leading_titles, normalize_name
from lore.resolve.titles import titles_conflict


def _books(lib: Path) -> dict[str, str]:
    conn = sqlite3.connect(f"file:{lib / 'lore.db'}?mode=ro", uri=True)
    return dict(conn.execute("SELECT id, title FROM books"))


def _nodes(lib: Path):
    db = kuzu.Database(str(lib / "kuzu" / "graph"), read_only=True)
    conn = kuzu.Connection(db)
    stubs = set()
    result = conn.execute("MATCH (a:Entity)-[:ALIAS_OF]->(:Entity) RETURN a.id")
    while result.has_next():
        stubs.add(result.get_next()[0])
    result = conn.execute(
        "MATCH (e:Entity) WHERE e.kind = 'Character' RETURN e.id, e.name, e.aliases, e.books")
    while result.has_next():
        eid, name, aliases, books = result.get_next()
        if eid not in stubs:
            yield eid, name, list(aliases or []), list(books or [])


def analyse(lib: Path):
    titles_of_book = _books(lib)
    per_book: dict[str, list[dict]] = {b: [] for b in titles_of_book}
    for eid, name, aliases, books in _nodes(lib):
        forms = [name, *aliases]
        titles = set().union(*(leading_titles(f) for f in forms))
        surname = (normalize_name(name).split() or [""])[-1]
        internal = any(titles_conflict(leading_titles(a), leading_titles(b))
                       for i, a in enumerate(forms) for b in forms[i + 1:])
        for book in books:
            per_book.setdefault(book, []).append({
                "id": eid, "name": name, "titles": titles, "surname": surname,
                "internal": internal})
    return titles_of_book, per_book


def groups(nodes: list[dict]) -> list[list[dict]]:
    by_surname: dict[str, list[dict]] = {}
    for node in nodes:
        if len(node["surname"]) > 2:
            by_surname.setdefault(node["surname"], []).append(node)
    found = []
    for members in by_surname.values():
        parent = list(range(len(members)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, a in enumerate(members):
            for j in range(i + 1, len(members)):
                if not titles_conflict(a["titles"], members[j]["titles"]):
                    parent[find(i)] = find(j)
        comps: dict[int, list[dict]] = {}
        for i, node in enumerate(members):
            comps.setdefault(find(i), []).append(node)
        found.extend(c for c in comps.values() if len(c) > 1)
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("lib")
    parser.add_argument("--examples", type=int, default=0)
    parser.add_argument("--surname", default="")
    args = parser.parse_args(argv)
    names, per_book = analyse(Path(args.lib).expanduser())
    for book, nodes in per_book.items():
        found = groups(nodes)
        excess = sum(len(g) - 1 for g in found)
        internal = sum(1 for n in nodes if n["internal"])
        print(f"{names.get(book, book)}: characters={len(nodes)} split_groups={len(found)} "
              f"excess_nodes={excess} gender_or_title_conflicting_nodes={internal}")
        for g in sorted(found, key=len, reverse=True)[:args.examples]:
            print("   ", g[0]["surname"], [n["name"] for n in g])
        if args.surname:
            for g in found:
                if g[0]["surname"] == args.surname.casefold():
                    print("   ", [n["name"] for n in g])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
