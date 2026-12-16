"""Bare given names decided one passage at a time (lore/resolve/given_names.py).

Invented names throughout: Ann Tarn and Ann Vole share a given name; Bram
Holt has his alone; "the Warden" is a title the text writes after an article.
"""
from pathlib import Path

import pytest

from lore.graph.loader import load_book
from lore.resolve.disambiguation import DisambiguationStore
from lore.resolve.given_names import (
    BY_ANSWER,
    BY_CHAPTER,
    BY_DEFAULT,
    BY_PASSAGE,
    Occurrence,
    Passage,
    excerpt,
    first_name,
    given_name,
    resolve_given_names,
)
from lore.resolve.normalize import entity_id
from lore.resolve.resolver import AliasRecord, CanonicalEntity, ResolutionResult

from tests.test_loader import _add_book, _chunk, _embed, _env, _never, _row, _rows

BOOK = "b0b0b0b0b0b0b0b0"
C = "Character"

TARN = entity_id("ann tarn", C)
VOLE = entity_id("ann vole", C)
ANN = entity_id("ann", C)
HOLT = entity_id("bram holt", C)


def _passages(spec):
    """{chapter: [text, ...]} -> passages in story order."""
    return [Passage(f"{BOOK}:{ch}:{i}", ch, text)
            for ch, texts in sorted(spec.items()) for i, text in enumerate(texts)]


def _resolution(mapping, entities, aliases=()):
    return ResolutionResult(
        entities=[CanonicalEntity(eid, name, C, tuple(sorted(al)), (BOOK,))
                  for eid, name, al in entities],
        aliases=list(aliases),
        mention_map={(name, C, BOOK): eid for name, eid in mapping.items()})


def test_given_name_and_its_limits() -> None:
    assert given_name("Ann", C) == "ann"
    assert given_name("M. Ann", C) == "ann"
    assert given_name("Ann Tarn", C) is None
    assert given_name("Ann", "Place") is None
    assert given_name("Ann's father", C) is None
    assert given_name("Captain", C) is None
    assert first_name("Ann Tarn", C) == "ann"
    assert first_name("young Tarn", C) is None  # a description, not a given name


def test_two_people_sharing_a_given_name_are_kept_apart_passage_by_passage() -> None:
    passages = _passages({
        1: ["Ann Tarn rode in.", "Ann laughed.", "x", "y", "z", "Ann slept.", "Ann Tarn left."],
        2: ["A long road.", "Ann Vole sang.", "Ann bowed."],
        3: ["Ann walked alone by the mill."],
    })
    resolution = _resolution(
        {"Ann": ANN, "Ann Tarn": TARN, "Ann Vole": VOLE},
        [(ANN, "Ann", {"ann"}), (TARN, "Ann Tarn", {"ann tarn"}),
         (VOLE, "Ann Vole", {"ann vole"})])
    occurrences = [Occurrence(p.chunk_id, "Ann Tarn" if "Tarn" in p.text else
                              "Ann Vole" if "Vole" in p.text else "Ann", C, p.text)
                   for p in passages if "Ann" in p.text]
    recorded = []
    out = resolve_given_names(BOOK, occurrences, resolution, passages,
                              record=recorded.append, decide=lambda q: None)
    pm = out.passage_map
    assert pm[(f"{BOOK}:1:1", "Ann", C)] == TARN     # next to the full name
    assert pm[(f"{BOOK}:1:5", "Ann", C)] == TARN     # in its chapter only
    assert pm[(f"{BOOK}:2:2", "Ann", C)] == VOLE
    # Chapter 3 names neither: asked, and until answered it takes the default,
    # the person with the most anchors in the book (Ann Tarn, named twice).
    assert pm[(f"{BOOK}:3:0", "Ann", C)] == TARN
    assert out.decided == {BY_PASSAGE: 3, BY_DEFAULT: 1}
    assert out.unattached == 0 and out.asked == 1 and out.defaulted == 1
    [question] = recorded
    assert question.mention == "Ann"
    assert "walked alone by the mill" in question.evidence
    assert {c.id for c in question.candidates} == {TARN, VOLE}


def test_an_answer_attaches_and_an_explicit_none_leaves_it_alone() -> None:
    passages = _passages({1: ["Ann Tarn rode in."], 2: ["Ann Vole sang."],
                          3: ["Ann walked alone."]})
    resolution = _resolution(
        {"Ann": ANN, "Ann Tarn": TARN, "Ann Vole": VOLE},
        [(ANN, "Ann", {"ann"}), (TARN, "Ann Tarn", {"ann tarn"}),
         (VOLE, "Ann Vole", {"ann vole"})])
    occurrences = [Occurrence(f"{BOOK}:1:0", "Ann Tarn", C), Occurrence(f"{BOOK}:2:0", "Ann Vole", C),
                   Occurrence(f"{BOOK}:3:0", "Ann", C)]
    out = resolve_given_names(BOOK, occurrences, resolution, passages, decide=lambda q: VOLE)
    assert out.passage_map == {(f"{BOOK}:3:0", "Ann", C): VOLE}
    assert out.decided == {BY_ANSWER: 1}
    none = resolve_given_names(BOOK, occurrences, resolution, passages,
                               decide=lambda q: None, refused=lambda q: True)
    assert none.unattached == 1 and none.decided == {}
    assert (f"{BOOK}:3:0", "Ann", C) not in none.passage_map  # stays with the bare entity


def test_one_person_s_name_outside_the_chapters_naming_them_is_asked() -> None:
    # The resolver gave every "Ann" to Ann Tarn (one full name holds it). In a
    # chapter that never names her the bare name is asked; answered none it is
    # someone else's, answered her it stays hers.
    passages = _passages({
        1: ["Ann was hanged at dawn in the square."],
        4: ["Ann Tarn came to town."], 5: ["Ann smiled at the baker."], 6: ["Ann Tarn left."],
    })
    resolution = _resolution(
        {"Ann": TARN, "Ann Tarn": TARN},
        [(TARN, "Ann Tarn", {"ann", "ann tarn"})],
        aliases=[AliasRecord(ANN, "Ann", C, TARN)])
    occurrences = [Occurrence(f"{BOOK}:1:0", "Ann", C, "Ann was hanged"),
                   Occurrence(f"{BOOK}:4:0", "Ann Tarn", C),
                   Occurrence(f"{BOOK}:5:0", "Ann", C),
                   Occurrence(f"{BOOK}:6:0", "Ann Tarn", C)]
    asked = []

    def decide(q):
        asked.append(q)
        return TARN if "baker" in q.evidence else None

    out = resolve_given_names(BOOK, occurrences, resolution, passages, decide=decide,
                              refused=lambda q: "baker" not in q.evidence)
    assert len(asked) == 2 and out.decided == {BY_ANSWER: 1}
    new = out.passage_map[(f"{BOOK}:1:0", "Ann", C)]
    assert new not in (TARN, ANN)  # ANN is the alias node pointing at Ann Tarn
    assert new == entity_id("ann#1", C)
    assert (f"{BOOK}:5:0", "Ann", C) not in out.passage_map  # stays Ann Tarn's
    names = {e.id: e.name for e in out.resolution.entities}
    assert names[new] == "Ann" and names[TARN] == "Ann Tarn"
    assert "ann" in next(e for e in out.resolution.entities if e.id == TARN).aliases


def test_a_bare_name_none_of_whose_mentions_stay_leaves_the_person() -> None:
    passages = _passages({1: ["Ann was hanged."], 4: ["Ann Tarn came."]})
    resolution = _resolution(
        {"Ann": TARN, "Ann Tarn": TARN}, [(TARN, "Ann Tarn", {"ann", "ann tarn"})],
        aliases=[AliasRecord(ANN, "Ann", C, TARN)])
    occurrences = [Occurrence(f"{BOOK}:1:0", "Ann", C, "Ann was hanged."),
                   Occurrence(f"{BOOK}:4:0", "Ann Tarn", C)]
    out = resolve_given_names(BOOK, occurrences, resolution, passages,
                              decide=lambda q: None, refused=lambda q: True)
    tarn = next(e for e in out.resolution.entities if e.id == TARN)
    assert tarn.aliases == ("ann tarn",)
    assert not out.resolution.aliases
    # The alias node is gone, so the bare name takes its own id.
    assert out.passage_map[(f"{BOOK}:1:0", "Ann", C)] == ANN


def _ann_book(chapters_of_bare):
    """Ann Tarn and Ann Vole named in chapters 1 and 2; bare "Ann" says
    nothing in `chapters_of_bare`'s chapters (a list of passage counts)."""
    spec = {1: ["Ann Tarn rode in."], 2: ["Ann Vole sang.", "Ann Vole left."]}
    for ch, n in chapters_of_bare.items():
        spec[ch] = [f"Ann walked by the mill of {ch}-{i}." for i in range(n)]
    passages = _passages(spec)
    resolution = _resolution(
        {"Ann": ANN, "Ann Tarn": TARN, "Ann Vole": VOLE},
        [(ANN, "Ann", {"ann"}), (TARN, "Ann Tarn", {"ann tarn"}),
         (VOLE, "Ann Vole", {"ann vole"})])
    occurrences = [Occurrence(p.chunk_id, "Ann Vole" if "Vole" in p.text else
                              "Ann Tarn" if "Tarn" in p.text else "Ann", C, p.text)
                   for p in passages]
    return passages, resolution, occurrences


def test_undecided_mentions_are_one_question_per_name_and_chapter() -> None:
    passages, resolution, occurrences = _ann_book({3: 6, 4: 2})
    recorded = []
    out = resolve_given_names(BOOK, occurrences, resolution, passages,
                              record=recorded.append, decide=lambda q: VOLE if "mill" in q.evidence else None)
    assert out.asked == 2 and len(recorded) == 2           # not 8 questions
    assert all(1 < len(q.evidence) <= 3 * 300 + 10 for q in recorded)
    assert out.decided == {BY_PASSAGE: 3, BY_ANSWER: 8} or out.decided[BY_ANSWER] == 8
    for ch, n in ((3, 6), (4, 2)):                         # one answer, every mention
        assert {out.passage_map[(f"{BOOK}:{ch}:{i}", "Ann", C)] for i in range(n)} == {VOLE}


def test_nothing_is_left_floating_without_an_answer() -> None:
    passages, resolution, occurrences = _ann_book({3: 3})
    out = resolve_given_names(BOOK, occurrences, resolution, passages)
    assert out.unattached == 0 and out.asked == 0
    assert out.decided[BY_DEFAULT] == 3 and out.defaulted == 1
    # Ann Vole is named in two passages, Ann Tarn in one: the default is Vole.
    assert {out.passage_map[(f"{BOOK}:3:{i}", "Ann", C)] for i in range(3)} == {VOLE}
    # The resolver's own target wins when it is a candidate.
    resolution.mention_map[("Ann", C, BOOK)] = TARN
    out = resolve_given_names(BOOK, occurrences, resolution, passages)
    assert out.passage_map == {} and out.decided[BY_DEFAULT] == 3


def test_the_budget_goes_to_the_largest_groups_and_the_rest_default() -> None:
    passages, resolution, occurrences = _ann_book({3: 2, 4: 5, 5: 3})
    recorded = []
    out = resolve_given_names(BOOK, occurrences, resolution, passages,
                              record=recorded.append, decide=lambda q: None,
                              question_budget=2)
    assert out.asked == 2 and out.defaulted == 3 and out.unattached == 0
    asked_text = " ".join(q.evidence for q in recorded)
    assert len(recorded) == 2
    sizes = sorted(len([k for k in out.how if k[0].split(":")[1] == str(ch)]) for ch in (3, 4, 5))
    assert sizes == [2, 3, 5]
    # chapters 4 (5 mentions) and 5 (3) are asked, chapter 3 (2) is not
    assert {q.mention for q in recorded} == {"Ann"}
    assert resolve_given_names(BOOK, occurrences, resolution, passages, record=lambda q: None,
                               decide=lambda q: None, question_budget=0).asked == 0


def test_a_surname_is_not_a_given_name() -> None:
    # "Vole" opens only a description ("Vole senior") and closes two full names.
    old = entity_id("vole senior", C)
    passages = _passages({1: ["Ann Vole sang.", "Vole spoke.", "Bea Vole nodded."],
                          2: ["Vole said no."]})
    resolution = _resolution(
        {"Vole": old, "Vole senior": old, "Ann Vole": VOLE, "Bea Vole": entity_id("bea vole", C)},
        [(old, "Vole senior", {"vole", "vole senior"}), (VOLE, "Ann Vole", {"ann vole"}),
         (entity_id("bea vole", C), "Bea Vole", {"bea vole"})])
    occurrences = [Occurrence(f"{BOOK}:1:1", "Vole", C), Occurrence(f"{BOOK}:2:0", "Vole", C),
                   Occurrence(f"{BOOK}:1:0", "Ann Vole", C), Occurrence(f"{BOOK}:1:2", "Bea Vole", C)]
    recorded = []
    out = resolve_given_names(BOOK, occurrences, resolution, passages,
                              record=recorded.append, decide=lambda q: None)
    assert recorded == [] and out.passage_map == {} and out.asked == 0


def test_possessive_and_parenthesised_forms_do_not_make_a_surname_a_given_name() -> None:
    # "Vole’ father" and "Vole (the old man)" are descriptions of Ann Vole's
    # kin, and a titled "Baroness Vole" does not open with the word either.
    old, baron = entity_id("vole old", C), entity_id("baroness vole", C)
    passages = _passages({1: ["Ann Vole sang.", "Vole spoke."]})
    resolution = _resolution(
        {"Vole": old, "Vole’ father": old, "Vole (the old man)": old, "Ann Vole": VOLE,
         "Baroness Vole": baron},
        [(old, "Vole’ father", {"vole"}), (VOLE, "Ann Vole", {"ann vole"}),
         (baron, "Baroness Vole", {"baroness vole"})])
    out = resolve_given_names(BOOK, [Occurrence(f"{BOOK}:1:1", "Vole", C),
                                     Occurrence(f"{BOOK}:1:0", "Ann Vole", C)],
                              resolution, passages, record=lambda q: None)
    assert out.asked == 0 and out.passage_map == {}


def test_a_title_written_after_an_article_is_not_a_given_name() -> None:
    passages = _passages({1: ["The Warden Holt spoke.", "the Warden nodded.",
                              "Then the Warden left."]})
    warden_holt = entity_id("warden holt", C)
    resolution = _resolution({"Warden": entity_id("warden", C), "Warden Holt": warden_holt},
                             [(entity_id("warden", C), "Warden", {"warden"}),
                              (warden_holt, "Warden Holt", {"warden holt"})])
    occurrences = [Occurrence(f"{BOOK}:1:0", "Warden Holt", C),
                   Occurrence(f"{BOOK}:1:1", "Warden", C), Occurrence(f"{BOOK}:1:2", "Warden", C)]
    out = resolve_given_names(BOOK, occurrences, resolution, passages)
    assert out.passage_map == {} and out.decided == {} and out.asked == 0


def test_excerpt_gives_the_sentence_and_its_neighbours() -> None:
    text = "One. Two. Ann came. Four. Five."
    assert excerpt(text, "Ann") == "Two. Ann came. Four."
    assert excerpt("No name here.", "Ann", "fallback sentence") == "fallback sentence"


@pytest.mark.asyncio
async def test_the_load_splits_a_shared_given_name_by_passage(tmp_path: Path) -> None:
    config, conn, kuzu, lance = _env(tmp_path)
    chunks = [_chunk(BOOK, 1, 0, "Ann Tarn met Bram Holt at the mill."),
              _chunk(BOOK, 1, 1, "Ann gave Bram Holt the key."),
              _chunk(BOOK, 2, 0, "Ann Vole was hanged in the square."),
              _chunk(BOOK, 2, 1, "Ann cursed the crowd.")]
    rows = [
        _row(f"{BOOK}:1:0", BOOK, "Ann Tarn", "MEETS", "Bram Holt", ["Ann Tarn", "Bram Holt"], [C, C]),
        _row(f"{BOOK}:1:1", BOOK, "Ann", "GIVES", "Bram Holt", ["Ann", "Bram Holt"], [C, C]),
        _row(f"{BOOK}:2:0", BOOK, "Ann Vole", "SUFFERS", "Bram Holt", ["Ann Vole", "Bram Holt"], [C, C]),
        _row(f"{BOOK}:2:1", BOOK, "Ann", "CURSES", "Bram Holt", ["Ann", "Bram Holt"], [C, C]),
    ]
    _add_book(config, conn, BOOK, chunks, rows)
    store = DisambiguationStore(config.disambiguation_dir)
    report = await load_book(config, conn, kuzu, lance, BOOK, _embed, _never,
                             disambiguation=store)
    mentions = dict(_rows(kuzu, "MATCH (c:Chunk)-[:MENTIONS]->(e:Entity)"
                                " WHERE e.name STARTS WITH 'Ann' RETURN c.id, e.id"))
    assert mentions[f"{BOOK}:1:1"] == TARN
    assert mentions[f"{BOOK}:2:1"] == VOLE
    assert report.given_attached == {BY_PASSAGE: 2}
    assert report.given_unattached == 0
    conn.close(); kuzu.close()
