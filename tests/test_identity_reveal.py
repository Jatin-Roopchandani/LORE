"""A name the book reveals to be the subject's own is linked from the reveal on,
and not before: the reader who has not reached it keeps the two apart.

The story is invented: the foundling Pip is, from chapter 5 on, shown to be the
squire Sir Aldo (named so in chapters 5, 6 and 7).
"""
from __future__ import annotations

import pytest

from lore.beats.store import Beat
from lore.db.kuzu_store import KuzuStore
from lore.query.identity import RevealedSelf, revealed_beats, revealed_selves
from lore.query.visible import VisibleBooks


@pytest.fixture
def graph(tmp_path):
    store = KuzuStore(tmp_path / "graph")
    for eid, name, kind in (("aldo", "Sir Aldo", "Character"), ("pip", "Pip", "Character"),
                            ("sam", "Sam", "Character"), ("keep", "The Keep", "Place")):
        store.execute("CREATE (:Entity {id: $id, name: $n, kind: $k, books: ['b'], aliases: []})",
                      {"id": eid, "n": name, "k": kind})

    def rel(a, b, raw, chapter):
        store.execute(
            "MATCH (a:Entity {id: $a}), (b:Entity {id: $b}) CREATE (a)-[:REL {predicate: "
            "'UNCATEGORIZED', predicate_raw: $raw, book_id: 'b', chapter_seq: $ch, "
            "chunk_id: $chunk, confidence: 0.9}]->(b)",
            {"a": a, "b": b, "raw": raw, "ch": chapter, "chunk": f"b:{chapter}:0"})

    for chapter in (5, 6, 7):
        rel("aldo", "pip", "IS_ALIAS_OF", chapter)
    rel("aldo", "sam", "IS_ALIAS_OF", 6)  # one stray edge is no reveal
    rel("aldo", "keep", "IS_ALIAS_OF", 5)
    rel("aldo", "keep", "IS_ALIAS_OF", 6)
    rel("aldo", "keep", "IS_ALIAS_OF", 7)  # a place is never the same person
    rel("aldo", "sam", "OPPOSES", 5)
    rel("aldo", "sam", "OPPOSES", 6)
    rel("aldo", "sam", "OPPOSES", 7)
    yield store
    store.close()


def test_the_revealed_name_is_linked_once_the_reader_has_read_the_reveal(graph) -> None:
    (one,) = revealed_selves(graph, "aldo", VisibleBooks({"b"}))
    assert one.entity_id == "pip" and one.names == ("Pip",)
    assert one.passages[0] == "b:5:0"  # the first passage is where the book says it
    (back,) = revealed_selves(graph, "pip", VisibleBooks({"b"}))
    assert back.entity_id == "aldo"


def test_before_the_reveal_the_two_stay_apart(graph) -> None:
    assert revealed_selves(graph, "aldo", VisibleBooks({"b"}, {"b": 4})) == []
    # Read to chapter 6 only two passages say it: not yet a reveal.
    assert revealed_selves(graph, "aldo", VisibleBooks({"b"}, {"b": 6})) == []


def _beat(i, entities, ids, text):
    return Beat(id=i, book_id="b", chapter_seq=1, chunk_id="b:1:0", entities=entities,
                entity_ids=ids, kind="action", text=text, quote="")


def test_the_linked_one_s_earlier_scenes_join_the_course() -> None:
    selves = [RevealedSelf("pip", ("Pip",), ("b:5:0",))]
    beats = [_beat("a", ("Pip",), ("pip",), "Pip is found in a box."),
             _beat("b", ("Mira",), ("mira",), "Pip never returns to the farm."),
             _beat("c", ("Sam",), ("sam",), "Sam sells grain.")]
    assert [b.id for b in revealed_beats(beats, selves)] == ["a", "b"]
    assert revealed_beats(beats, []) == []


def test_a_scene_told_before_the_reveal_near_a_passage_naming_it_is_its_origin() -> None:
    one = RevealedSelf("pip", ("Pip",), ("b:5:0",), mentions=("b:2:8",))
    beats = [Beat(id=str(i), book_id="b", chapter_seq=2, chunk_id=f"b:2:{i}", entities=("x",),
                  entity_ids=("x",), kind="action", text="a box is opened", quote="")
             for i in (3, 5, 6, 8, 12)]
    assert [b.id for b in revealed_beats(beats, [one])] == ["5", "6", "8"]  # within 3 of 8
