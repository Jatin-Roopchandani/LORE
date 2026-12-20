"""Threads tied to the subject: the selection's threads, the
graph's ties shown to it, a thread's section and its chain in "Putting it
together", and nothing past the reading position.

The story is invented: Mira Cole's buried newborn is dug up alive by a gardener in
a scene that never names her, and later comes to the keep as Kit Rowe.
"""
from __future__ import annotations

import re

import pytest

from lore.beats.store import Beat, save_beats
from lore.db.kuzu_store import KuzuStore
from lore.db.sqlite import open_db
from lore.inference.providers.schema import strict_schema
from lore.mcp.stores import open_stores
from lore.query import storymap
from lore.query.identity import (
    MapThread,
    Thread,
    ThreadsReply,
    identity_of,
    tied_beats,
    parse_threads,
    threads_prompt,
    tie_weight,
    ties,
)
from lore.query.scope import resolve_scopes
from lore.query.storymap import Arc, MapSection, MapSelection, with_threads
from tests.position_fixtures import HOLLOW
from tests.test_query_storymap import MapModels, _beat_line, ask, position
from tests.test_query_storymap import config as storymap_config  # noqa: F401

SUBJECT_Q = "Tell me everything about Mira Cole."
CHAIN = "Mira Cole's buried child appears to have been raised by the gardener as Kit Rowe."


@pytest.fixture
def config(storymap_config):  # noqa: F811
    config = storymap_config
    conn = open_db(config.sqlite_path)
    extra = [("hb1", 2, "CHILDBEAT a gardener digs a buried newborn out alive", "the gardener",
              None),
             ("hb2", 1, "KITBEAT Kit Rowe, the gardener's foster son, comes to the keep",
              "Kit Rowe", "h_kit"),
             ("hb2", 3, "LATEKIN Kit Rowe is named heir to the keep", "Kit Rowe", "h_kit")]
    for i, (book, chapter, text, who, entity) in enumerate(extra):
        beat = Beat(id=f"thread-{i}", book_id=book, chapter_seq=chapter,
                    chunk_id=f"{book}:{chapter}:0", entities=(who,), kind="action", text=text,
                    quote=f"MARK-{book}-{chapter}")
        save_beats(conn, book, chapter, 20 + i, [beat])
        conn.execute("UPDATE beat_entities SET entity_id = ? WHERE beat_id = ?", (entity, beat.id))
    conn.commit()
    conn.close()
    graph = KuzuStore(config.kuzu_dir / "graph")
    graph.execute("CREATE (:Entity {id: 'h_kit', name: 'Kit Rowe', kind: 'Character',"
                  " books: ['hb2'], aliases: []})")
    for subject, obj, book, chapter, raw in [
            ("h_mira", "h_kit", "hb1", 2, "IS_MOTHER_OF"),  # stated in the gardener's scene
            ("h_mira", "h_dorn", "hb2", 3, "MARRIED_TO")]:  # past the position below
        graph.execute(
            "MATCH (s:Entity {id: $s}), (o:Entity {id: $o}) CREATE (s)-[:REL {predicate:"
            " 'UNCATEGORIZED', predicate_raw: $p, evidence: 'x', confidence: 0.9, chunk_id: $c,"
            " book_id: $b, chapter_seq: $ch, run_id: 'r'}]->(o)",
            {"s": subject, "o": obj, "p": raw, "c": f"{book}:{chapter}:0", "b": book,
             "ch": chapter})
    graph.close()
    position(config, "hb2", 2)
    return config


@pytest.fixture
def threads_on(monkeypatch):
    monkeypatch.setattr(storymap, "STORY_MAP", True)


class ThreadModels(MapModels):
    async def decompose(self, prompt, schema):
        self.calls.append(("decompose", prompt))
        return schema.model_validate({"sub_questions": [{"question": SUBJECT_Q}],
                                      "depth": "focused"})

    async def generate(self, prompt, schema):
        if schema is MapSelection:
            self.calls.append(("selection", prompt))
            return self.selection(prompt, re.findall(r"^(b\d+) ", prompt, re.M))
        return await super().generate(prompt, schema)


def only_named(prompt, ids):
    """Sections from the scenes that name Mira only, and the child as a thread."""
    named = [_beat_line(prompt, "greets Mira Cole"), _beat_line(prompt, "BEAT-hb2-2")]
    return MapSelection(
        answerable=True,
        sections=[MapSection(heading="Mira on the road", focus="Mira's travels.", beats=named)],
        threads=[MapThread(thread="her buried child",
                           beats=[_beat_line(prompt, "CHILDBEAT"), _beat_line(prompt, "KITBEAT"),
                                  "b999"],
                           chain=CHAIN)])


async def _ask(config, scripted):
    return await ask(config, scripted, question=SUBJECT_Q)


# --- the ties the graph knows --------------------------------------------------------------

@pytest.mark.parametrize("predicate,raw,weight", [
    ("UNCATEGORIZED", "IS_FATHER_OF", 3), ("MEMBER_OF", "CHILD_OF", 3),
    ("UNCATEGORIZED", "FOSTER_MOTHER_OF", 3), ("LOVES", "MARRIED", 3),
    # LOVES or KILLS put on a verb that does not spell it is no such tie (the kind
    # rules read it as uncategorized).
    ("LOVES", "ADMIRES", 0), ("KILLS", "SHOT", 0), ("KILLS", "KILLED", 2),
    ("UNCATEGORIZED", "BURIED", 2),
    ("UNCATEGORIZED", "PRISONER_OF", 0), ("INTERACTS_WITH", "PERSONALLY_GREETS", 0),
    ("LOCATED_IN", "LIVES_IN", 0)])
def test_a_tie_weighs_by_what_the_relationship_is(predicate, raw, weight) -> None:
    assert tie_weight(predicate, raw) == weight


@pytest.mark.parametrize("predicate,raw,kinds,weight", [
    ("PARENT_OF", "IS_MOTHER_OF", ("Character", "Character"), 3),
    ("UNCATEGORIZED", "IS_SON_OF", ("Character", "Character"), 3),
    # The kind rules the graph is read with: a person's "child of" a house is
    # membership, and of a place no kinship at all.
    ("UNCATEGORIZED", "IS_SON_OF", ("Character", "Faction"), 0),
    ("UNCATEGORIZED", "IS_FATHER_OF", ("Character", "Place"), 0),
    ("BECOMES", "BECOMES", ("Faction", "Character"), 0)])
def test_a_tie_is_read_with_the_graph_s_kind_rules(predicate, raw, kinds, weight) -> None:
    assert tie_weight(predicate, raw, *kinds) == weight


def test_the_subject_s_ties_are_those_the_reader_has_reached(config) -> None:
    with open_stores(config) as s:
        (scope,) = resolve_scopes(s.conn, HOLLOW)
        tied, chunks = ties(s.kuzu, "h_mira", scope.books)
    assert tied[0] == "h_kit"  # kin first
    assert "h_ren" in tied  # betrayed her (chapter 3 of the first book, read)
    assert "h_dorn" not in tied  # married only past the position
    assert "hb1:2:0" in chunks and "hb2:3:0" not in chunks


# --- the selection --------------------------------------------------------------------------

def test_the_answer_and_threads_are_required_in_the_schema_the_model_is_given() -> None:
    schema = strict_schema(MapSelection)
    for name in ("answer", "settled", "scope", "threads"):
        assert name in schema["required"]
        assert "anyOf" not in schema["properties"][name], name  # not nullable
    got = MapSelection.model_validate({"answerable": True})
    assert got.threads == [] and got.settled is True and got.answer.text == ""


async def test_the_selection_is_shown_the_beats_tied_to_the_subject(config, threads_on) -> None:
    scripted = ThreadModels(only_named)
    await _ask(config, scripted)
    prompt = scripted.prompts("selection")[0]
    flat = " ".join(prompt.split())
    assert '"threads"' in prompt and "Follow each thread forward to what it became" in flat
    assert "must be followed to that person" in flat
    hint = prompt.split("tied to Mira Cole", 1)[1].split("\n", 1)[0]
    # The gardener's scene never names Mira, but it states the tie: it is pointed out.
    assert _beat_line(prompt, "CHILDBEAT") in hint
    # The graph calls the child Kit Rowe, but no passage stating the tie does: who
    # the child became is the reader's (and the selection's) to piece together,
    # never handed over from the graph, which knows the whole book.
    assert "Kit Rowe" not in hint and _beat_line(prompt, "KITBEAT") not in hint
    # One the passage stating the tie names is given by that name.
    assert "Old Tam" in hint
    assert "LATEKIN" not in prompt and "h_dorn" not in prompt


async def test_a_thread_that_never_names_the_subject_gets_a_section_and_its_chain(
        config, threads_on, monkeypatch) -> None:
    # No keyword passages: in this small library they would fill the first section
    # with every passage naming Mira, the thread's among them.
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    scripted = ThreadModels(only_named)
    answer, _ = await _ask(config, scripted)
    assert answer.template == "storymap"
    headings = [s.heading for s in answer.sections]
    assert "Her buried child" in headings
    thread = answer.sections[headings.index("Her buried child")]
    chunks = {answer.claims[k - 1].passage for k in range(thread.claims_start,
                                                          thread.claims_end + 1)}
    cited = {p.chunk_id for p in answer.passages if p.n in chunks}
    assert {"hb1:2:0", "hb2:1:0"} <= cited
    # Story order: the thread starts in the first book's second chapter.
    assert headings.index("Her buried child") < headings.index(storymap.PIECE_HEADING)
    piece = answer.sections[headings.index(storymap.PIECE_HEADING)]
    assert any("Kit Rowe" in p.text and p.kind == "reading" and len(p.passages) >= 2
               for p in piece.prose)


class AbsentLead(ThreadModels):
    """The short answer's writer says what the facts do not give, then a fact."""

    async def generate(self, prompt, schema):
        if "sentences" in getattr(schema, "model_fields", {}) and \
                "this is the short answer that opens" in prompt:  # a lead or a recap's
            from lore.query.write import Prose, Sentence
            return Prose(sentences=[
                Sentence(text="The facts do not name where Mira was born.", claims=[1]),
                Sentence(text="Mira Cole walked the long road.", claims=[1])])
        return await super().generate(prompt, schema)


async def test_the_short_answer_never_says_what_the_facts_do_not_give(
        config, threads_on) -> None:
    answer, _ = await _ask(config, AbsentLead(only_named))
    assert all("facts" not in s.text for s in answer.short_answer)
    assert any("long road" in s.text for s in answer.short_answer)


async def test_a_chain_that_says_more_than_its_facts_is_restated_once_and_stands(
        config, threads_on, monkeypatch) -> None:
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))

    def overreaching(prompt, ids):
        selection = only_named(prompt, ids)
        selection.threads[0].chain = CHAIN.replace("raised by", "raised in disgrace by")
        return selection
    scripted = ThreadModels(overreaching, reject=("in disgrace",))
    answer, _ = await _ask(config, scripted)
    assert len(scripted.prompts("restate")) == 1
    together = [s for s in answer.sections if s.heading == storymap.PIECE_HEADING]
    assert together and "raised by the gardener as Kit Rowe" in together[0].text
    assert "disgrace" not in answer.text


async def test_a_thread_never_reaches_past_the_reading_position(config, threads_on) -> None:
    def reaching(prompt, ids):
        got = only_named(prompt, ids)
        got.threads[0].beats.append("b9999")
        return got
    scripted = ThreadModels(reaching)
    answer, _ = await _ask(config, scripted)
    seen = "\n".join(p for k, p in scripted.calls if k != "decompose")
    assert "LATEKIN" not in seen and "MARK-hb2-3" not in seen
    assert "hb2:3:0" not in {p.chunk_id for p in answer.passages}


# --- where a thread's beats go ----------------------------------------------------------------

def _beats(*ids):
    return tuple(Beat(id=i, book_id="x", chapter_seq=n, chunk_id=f"x:{n}:0", entities=(),
                      kind="action", text=i, quote=i) for n, i in enumerate(ids, start=1))


def test_a_thread_mostly_told_joins_its_section_and_another_gets_its_own() -> None:
    a, b, c, d, e = _beats("a", "b", "c", "d", "e")
    order = {x.id: i for i, x in enumerate((a, b, c, d, e))}
    arcs = [Arc("First", "f", (a, b)), Arc("Last", "l", (e,))]
    joined = with_threads(arcs, [Thread("told", (a, b, c))], order)
    assert [x.id for x in joined[0].beats] == ["a", "b", "c"] and len(joined) == 2
    own = with_threads(arcs, [Thread("untold", (c, d))], order)
    assert [x.heading for x in own] == ["First", "Untold", "Last"]  # story order


def test_a_full_plan_folds_a_thread_into_the_nearest_section() -> None:
    a, b, c, d, e = _beats("a", "b", "c", "d", "e")
    order = {x.id: i for i, x in enumerate((a, b, c, d, e))}
    arcs = [Arc("First", "f", (a,)), Arc("Last", "l", (e,))]
    got = with_threads(arcs, [Thread("thread", (b,))], order, most=2)
    assert len(got) == 2 and [x.id for x in got[0].beats] == ["a", "b"]


# --- the shared interface (identity.py), as the codex will use it ---------------------------

def test_the_subject_s_names_are_those_a_visible_passage_gives(config) -> None:
    with open_stores(config) as s:
        (scope,) = resolve_scopes(s.conn, HOLLOW)
        who = identity_of(s.conn, s.kuzu, "h_ren", scope.books, seed=("Old Tam",))
    names = {n.name: n.passages for n in who.names}
    # Met as Old Tam; the passage that names him both ways links Ren Ashby.
    assert names["Ren Ashby"][0] == "hb1:3:0" and "hb1:1:0" in names["Old Tam"]
    position(config, "hb1", 2)
    with open_stores(config) as s:
        (scope,) = resolve_scopes(s.conn, HOLLOW)
        who = identity_of(s.conn, s.kuzu, "h_ren", scope.books, seed=("Old Tam",))
    # Before chapter 3 no passage the reader has read calls him Ren Ashby.
    assert [n.name for n in who.names] == ["Old Tam"]


def _merged_early(config) -> None:
    """A passage in chapter 2 that uses the subject's other name alone, which the
    graph (built from the whole book) folds into the subject, with a tie in it."""
    conn = open_db(config.sqlite_path)
    conn.execute("INSERT INTO chunks (id, book_id, chapter_seq, scene_seq, seq, text) VALUES"
                 " ('hb1:2:1', 'hb1', 2, 0, 1, 'Ren Ashby buried Dorn Vale''s ledger in a field.')")
    conn.commit()
    conn.close()
    graph = KuzuStore(config.kuzu_dir / "graph")
    graph.execute("CREATE (:Chunk {id: 'hb1:2:1', book_id: 'hb1', chapter_seq: 2})")
    for node in ("h_ren", "h_dorn"):
        graph.execute("MATCH (c:Chunk {id: 'hb1:2:1'}), (e:Entity {id: $e})"
                      " CREATE (c)-[:MENTIONS]->(e)", {"e": node})
    graph.execute(
        "MATCH (s:Entity {id: 'h_ren'}), (o:Entity {id: 'h_dorn'}) CREATE (s)-[:REL {predicate:"
        " 'UNCATEGORIZED', predicate_raw: 'BURIED', evidence: 'x', confidence: 0.9,"
        " chunk_id: 'hb1:2:1', book_id: 'hb1', chapter_seq: 2, run_id: 'r'}]->(o)")
    graph.close()


def test_a_name_the_graph_merged_is_not_known_until_a_read_passage_links_it(config) -> None:
    _merged_early(config)
    position(config, "hb1", 2)
    with open_stores(config) as s:
        (scope,) = resolve_scopes(s.conn, HOLLOW)
        who = identity_of(s.conn, s.kuzu, "h_ren", scope.books, seed=("Old Tam",))
    # The reader has read "Ren Ashby" but nothing yet says Old Tam is he: not his
    # name, and what Ren Ashby did is no tie of Old Tam's.
    assert [n.name for n in who.names] == ["Old Tam"]
    assert "h_dorn" not in who.tied and "hb1:2:1" not in who.tie_passages
    position(config, "hb1", 3)
    with open_stores(config) as s:
        (scope,) = resolve_scopes(s.conn, HOLLOW)
        who = identity_of(s.conn, s.kuzu, "h_ren", scope.books, seed=("Old Tam",))
    assert "Ren Ashby" in [n.name for n in who.names] and "h_dorn" in who.tied


def test_a_beat_under_a_name_not_yet_linked_is_not_the_subject_s() -> None:
    def beat(i, text, names):
        return Beat(id=f"x{i}", book_id="hb1", chapter_seq=i, chunk_id=f"hb1:{i}:0",
                    entities=names, entity_ids=("h_ren",) * len(names), kind="action",
                    text=text, quote="q")
    met = beat(1, "Old Tam buries a ledger", ("Old Tam",))
    unlinked = beat(2, "Ren Ashby buries a ledger", ("Ren Ashby",))
    got, _ = tied_beats([met, unlinked], "h_ren", ["h_dorn"], {"hb1:1:0", "hb1:2:0"},
                        known_as=("Old Tam",))
    # Both passages state a tie; only the one naming him as the reader knows him is
    # his (the subject's own beats come last): the other is a tie's beat, not his.
    assert got == [unlinked, met]


def test_threads_can_be_asked_for_alone_and_parsed_over_known_beats() -> None:
    prompt = threads_prompt("Mira Cole", "b1 a gardener digs up a newborn\nb2 Kit Rowe comes",
                            tied_ids=["b1"])
    assert "Person: Mira Cole" in prompt and '"chain"' in prompt and "b1" in prompt
    assert "question" not in prompt
    beats = {f"b{i}": Beat(id=f"x{i}", book_id="x", chapter_seq=i, chunk_id=f"x:{i}:0",
                           entities=(), kind="action", text="t", quote="q") for i in (1, 2)}
    reply = ThreadsReply(threads=[MapThread(thread="her child", beats=["b2", "b1", "b9"],
                                            chain="Her child appears to be Kit Rowe."),
                                  MapThread(thread="nothing", beats=["b9"])])
    got = parse_threads(reply.threads, lambda ids: [beats[i] for i in ids if i in beats],
                        order={"x1": 0, "x2": 1})
    assert [(t.name, [b.id for b in t.beats], t.chain) for t in got] == [
        ("her child", ["x1", "x2"], "Her child appears to be Kit Rowe.")]

# --- the same event told elsewhere -----------------------------------------------------------

def _event_library(extra=()):
    """An invented book: forty chapters of eight passages, each passage with words
    of its own; the scene where a name begins (chapter 2) and a scene in chapter 9
    share rare words: a lantern, a spade, linen, an orchard, a cradle."""
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE chunks (id TEXT, book_id TEXT, chapter_seq INTEGER, text TEXT)")
    shared = "lantern spade linen orchard cradle midnight hollow buried"
    rows = {}
    for ch in range(1, 41):
        for i in range(8):
            rows[f"ev:{ch}:{i}"] = (ch, " ".join(f"w{ch}x{i}y{k} common words here"
                                                 for k in range(6)))
    rows["ev:2:1"] = (2, f"{shared} Wren is named at the gate " + rows["ev:2:1"][1])
    rows["ev:9:2"] = (9, f"{shared} the lady and her lord speak of the night " + rows["ev:9:2"][1])
    for chunk, text in extra:
        ch = int(chunk.split(":")[1])
        rows[chunk] = (ch, f"{shared} {text} " + rows[chunk][1])
    conn.executemany("INSERT INTO chunks VALUES (?, 'ev', ?, ?)",
                     [(c, ch, t) for c, (ch, t) in rows.items()])
    return conn


def test_a_scene_elsewhere_that_tells_the_same_event_is_found() -> None:
    from lore.query.identity import same_event
    pairs = same_event(_event_library(), ["ev:2:1"], None)
    assert len(pairs) == 1
    own, other = pairs[0]
    assert "ev:2:1" in own and "ev:9:2" in other


def test_the_same_telling_nearby_or_a_scene_naming_the_subject_is_not_another_scene() -> None:
    from lore.query.identity import same_event
    # Two chapters on, it is the same telling going on; a passage that names the
    # subject is one the reader already links.
    pairs = same_event(_event_library([("ev:4:2", "the tale goes on")]), ["ev:2:1"], None,
                       met={"ev:9:2"})
    assert all("ev:9:2" not in other and "ev:4:2" not in other for _, other in pairs)


def test_no_scene_past_the_reading_position_tells_the_event() -> None:
    from lore.query.identity import same_event
    from lore.query.visible import VisibleBooks
    assert same_event(_event_library(), ["ev:2:1"], VisibleBooks(["ev"], {"ev": 8})) == []


def test_a_name_begins_at_its_earliest_passage() -> None:
    from lore.query.identity import NameLink, name_origins
    conn = _event_library()
    names = [NameLink("Wren", ("ev:5:0", "ev:2:1")), NameLink("Kit", ("ev:7:3",)),
             NameLink("Wren Hale", ("ev:5:0",))]
    assert name_origins(conn, names) == ["ev:2:1", "ev:5:0", "ev:7:3"]


# --- the inference for a shared event ---------------------------------------------------------

FIELDS = ("Mira Cole", "the mother of", "the newborn the gardener dug out alive")
SHARED = "So Mira Cole appears to be the mother of the newborn the gardener dug out alive."


def _paired(monkeypatch, pairs=((("hb1:1:0",), ("hb1:2:0",)),)):
    """same_event, as if the scene where Mira's name begins and the gardener's scene
    shared their rare words."""
    from lore.query import identity
    calls = []

    def fake(conn, origins, books, met=frozenset()):
        calls.append(origins)
        return [tuple(map(tuple, p)) for p in pairs]
    monkeypatch.setattr(identity, "same_event", fake)
    return calls


class SharedModels(ThreadModels):
    """The shared-event question answered `verdict` for the first pair."""

    def __init__(self, selection, verdict="yes", fields=FIELDS, **kw):
        super().__init__(selection, **kw)
        self.verdict, self.fields = verdict, fields

    async def generate(self, prompt, schema):
        from lore.query.identity import SharedEvent, SharedEvents
        if schema is SharedEvents:
            self.calls.append(("shared", prompt))
            subject, relation, others = self.fields
            return SharedEvents(scenes=[SharedEvent(pair=1, continues=self.verdict,
                                                    subject=subject, relation=relation,
                                                    others=others)])
        return await super().generate(prompt, schema)


def _plain_plan(prompt, ids):
    return MapSelection(answerable=True, sections=[MapSection(
        heading="Mira on the road", focus="Mira's travels.",
        beats=[_beat_line(prompt, "greets Mira Cole"), _beat_line(prompt, "BEAT-hb2-2")])])


async def test_a_shared_event_is_asked_once_checked_and_opens_an_everything_answer(
        config, threads_on, monkeypatch) -> None:
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    _paired(monkeypatch)
    scripted = SharedModels(_plain_plan)
    answer, _ = await _ask(config, scripted)
    asked = scripted.prompts("shared")
    assert len(asked) == 1
    flat = " ".join(asked[0].split())
    assert "Person: Mira Cole" in flat and "Scene A:" in flat and "Scene B:" in flat
    assert "MARK-hb1-1" in asked[0] and "MARK-hb1-2" in asked[0]
    together = [s for s in answer.sections if s.heading == storymap.PIECE_HEADING]
    reading = [p for p in together[0].prose if "mother of the newborn" in p.text]
    assert reading and reading[0].kind == "reading" and len(reading[0].passages) >= 2
    first = answer.short_answer[0]
    assert first.kind == "reading" and "mother of the newborn" in first.text


async def test_a_shared_event_does_not_open_a_short_answer_for_one_fact(
        config, threads_on, monkeypatch) -> None:
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    _paired(monkeypatch)
    answer, _ = await ask(config, SharedModels(_plain_plan),
                          question="Where did Mira Cole meet Ren Ashby?")
    assert all("mother of the newborn" not in s.text for s in answer.short_answer)


@pytest.mark.parametrize("verdict,fields", [
    ("no", ("", "", "")), ("unsure", ("", "", "")),
    # A yes with no relation, or no others, says nothing.
    ("yes", ("Mira Cole", "", "the newborn")), ("yes", ("Mira Cole", "the mother of", ""))])
async def test_a_no_an_unsure_or_an_unfollowable_yes_adds_nothing(
        config, threads_on, monkeypatch, verdict, fields) -> None:
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    _paired(monkeypatch)
    answer, _ = await _ask(config, SharedModels(_plain_plan, verdict, fields))
    assert "newborn" not in answer.text


async def test_no_shared_event_question_when_no_scene_matches(
        config, threads_on, monkeypatch) -> None:
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    calls = _paired(monkeypatch, pairs=())
    scripted = SharedModels(_plain_plan)
    await _ask(config, scripted)
    assert calls and scripted.prompts("shared") == []


async def test_a_shared_event_that_fails_its_check_is_not_told(
        config, threads_on, monkeypatch) -> None:
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    _paired(monkeypatch)

    class Stubborn(SharedModels):
        async def generate(self, prompt, schema):
            if schema is storymap.Restated:
                self.calls.append(("restate", prompt))
                return storymap.Restated(readings=[SHARED])
            return await super().generate(prompt, schema)
    answer, _ = await _ask(config, Stubborn(_plain_plan, reject=("mother of the newborn",)))
    assert "mother of the newborn" not in answer.text


async def test_a_shared_event_has_its_own_claims_and_check_apart_from_other_readings(
        config, threads_on, monkeypatch) -> None:
    """A link between two scenes is never starved by another reading: its facts
    are asked for over its own two scenes, in a claims call of its own."""
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    _paired(monkeypatch)
    scripted = SharedModels(only_named)
    answer, _ = await _ask(config, scripted)
    asked = [p for k, p in scripted.calls if k == "claims" and "conclusions rest on" in p]
    flat = [" ".join(p.split()) for p in asked]
    alone = [p for p in flat if "mother of the newborn" in p]
    assert len(alone) == 1 and CHAIN[:40] not in alone[0]
    assert "MARK-hb1-1" in alone[0] and "MARK-hb1-2" in alone[0]  # its own two scenes
    together = [s for s in answer.sections if s.heading == storymap.PIECE_HEADING]
    assert any("mother of the newborn" in p.text for p in together[0].prose)


def test_a_shared_scene_yes_is_written_by_code_from_its_fields() -> None:
    """Code writes the sentence, about the subject's display name, whichever of
    its names the reply used. A no keeps nothing, whatever its fields say."""
    from lore.query.identity import SharedEvent, SharedEvents, parse_shared
    reply = SharedEvents(scenes=[
        SharedEvent(pair=1, continues="yes", subject=" wren  hale", relation="is the son of",
                    others="the lady of the mill."),
        SharedEvent(pair=2, continues="no", subject="Wren", relation="the same man as",
                    others="the miller"),
        SharedEvent(pair=3, continues="yes", subject="", relation="", others="the lady"),
        SharedEvent(pair=9, continues="yes", subject="Wren", relation="the son of",
                    others="the lord")])
    assert parse_shared(reply, 3, ["Wren", "Wren Hale"]) == {
        0: "So Wren appears to be the son of the lady of the mill."}
    assert parse_shared(None, 3, ["Wren"]) == {}


def test_the_shared_event_question_shows_both_scenes_cut_near_their_middle() -> None:
    from lore.query.identity import NameLink, shared_event_prompt
    conn = _event_library()
    own = tuple(f"ev:2:{i}" for i in range(7))
    other = tuple(f"ev:9:{i}" for i in range(7))
    prompt, shown = shared_event_prompt(conn, "Wren", [NameLink("Wren", ("ev:2:1",)),
                                                       NameLink("Kit", ("ev:7:3",))],
                                        [(own, other)] * 5)
    assert len(shown) == 3  # SHARED_PAIRS, the closest first
    assert "Person: Wren (also known to the reader as Kit)" in prompt
    assert "Pair 3" in prompt and "Pair 4" not in prompt
    # Asked whether one person or thing runs from one scene into the other, not
    # whether the two scenes tell one event.
    assert '"continues"' in prompt and "picks up where the other leaves off" in prompt
    assert "same event" not in prompt
    assert "tells nothing new" in prompt  # a yes must tell the reader something new
    flat_prompt = " ".join(prompt.split())
    assert '"subject": exactly one of these names of the person: "Wren", "Kit"' in flat_prompt
    assert '"conclusion"' not in prompt  # code writes the sentence
    a, b = shown[0]
    assert "ev:2:3" in a and "ev:9:3" in b  # the middle is kept


def test_a_cut_scene_keeps_the_passages_that_share_the_other_scene_s_words() -> None:
    """A long scene cut to fit keeps what ties it to the other scene (the box,
    the garden), not merely its middle."""
    from lore.query.identity import _cut
    filler = {f"a{i}": " ".join(f"plain{i}x{k} talk" for k in range(40)) for i in range(7)}
    texts = {**filler, "a0": "the infant lay in a casket under the mulberry " + filler["a0"]}
    texts.update({f"b{i}": " ".join(f"other{i}x{k} talk" for k in range(40)) for i in range(5)})
    texts["b4"] = "he dug beneath the mulberry for the casket " + texts["b4"]
    own, other = [f"a{i}" for i in range(7)], [f"b{i}" for i in range(5)]
    size = len(texts["a3"]) * 2 + 60
    kept = _cut(own, texts, size, against=other)
    assert "a0" in kept and len(kept) == 2
    assert _cut(other, texts, size, against=own)[-1] == "b4"


# --- from the gate traces: case, the others, a passing overload ---------------------------

def test_the_reader_s_names_are_offered_once_each_in_the_book_s_casing() -> None:
    """A graph alias in lower case ("wren hale") is the same name as the book's
    "Wren Hale": offered once, in the book's form; one known only in lower case
    is capitalised, small linking words kept small."""
    from lore.query.identity import reader_forms
    assert reader_forms(["Wren", "wren hale", "Wren Hale", "wren", "kit of the mill"]) == [
        "Wren", "Wren Hale", "Kit of the Mill"]


def test_a_yes_in_lower_case_is_written_with_the_name_as_the_book_has_it() -> None:
    from lore.query.identity import SharedEvent, SharedEvents, parse_shared
    reply = SharedEvents(scenes=[SharedEvent(pair=1, continues="yes", subject="kit",
                                             relation="the child of", others="Lady Ashby")])
    assert parse_shared(reply, 1, ["Wren", "kit", "Count Kit"]) == {
        0: "So Wren appears to be the child of Lady Ashby."}
    assert parse_shared(reply, 1, ["kit", "Count Kit"]) == {
        0: "So Kit appears to be the child of Lady Ashby."}


def test_a_yes_in_an_unlisted_name_still_says_it_of_the_display_name() -> None:
    """A trace case: the reply named the subject by a lower-case alias and gave
    the one other party; the sentence is about the display name all the same."""
    from lore.query.identity import SharedEvent, SharedEvents, parse_shared
    reply = SharedEvents(scenes=[SharedEvent(pair=2, continues="yes", subject="mr. kit",
                                             relation="the child of",
                                             others="Lady Ashby and Sir Orm")])
    assert parse_shared(reply, 2, ["M. Wren", "wren", "kit"]) == {
        1: "So M. Wren appears to be the child of Lady Ashby and Sir Orm."}


def test_the_question_asks_for_every_one_the_subject_relates_to() -> None:
    from lore.query.identity import SHARED_EVENT_PROMPT
    flat = " ".join(SHARED_EVENT_PROMPT.split())
    assert "every one of them" in flat


async def test_a_shared_link_lost_to_a_passing_overload_is_asked_once_more(
        config, threads_on, monkeypatch) -> None:
    """Both cascade models overloaded at the check: the link is checked once more
    after the cool-down, not silently lost."""
    monkeypatch.setattr(storymap, "keyword_candidates", lambda *a, **k: ([], []))
    monkeypatch.setattr(storymap, "RETRY_AFTER", 0)
    _paired(monkeypatch)

    class Overloaded(SharedModels):
        failed = False

        async def generate(self, prompt, schema):
            if not self.failed and "sentence (reading): So Mira" in prompt:
                self.failed = True
                raise RuntimeError("every configured model refused the request (503)")
            return await super().generate(prompt, schema)
    scripted = Overloaded(_plain_plan)
    answer, _ = await _ask(config, scripted)
    assert scripted.failed
    together = [s for s in answer.sections if s.heading == storymap.PIECE_HEADING]
    assert together and any("mother of the newborn" in p.text for p in together[0].prose)


async def test_a_shared_reading_reads_its_two_scenes_even_where_the_map_holds_part() -> None:
    """A trace case: the claims for a shared link cited the scenes' passages, but
    only a beat or two of the map sat on them, so the reading was never asked.
    Its scenes' own passages are read for it and count as its grounds."""
    from types import SimpleNamespace
    seen = {}

    def fake_evidence(conn, beats, *, scope, books, max_chars, extra=()):
        seen["extra"] = list(extra)
        return SimpleNamespace(passages=[])  # too few: stops before any model call

    orig = storymap.arc_evidence
    storymap.arc_evidence = fake_evidence
    try:
        item = storymap.Inference("So Mira appears to be the mother of Ann.", (),
                                  ("hb1:1:0", "hb1:1:1", "hb1:2:0"))
        # no beats at all: every scene chunk is extra
        out = await storymap.checked_readings(
            "q", [item], conn=None, scope=None, books={}, titles={},
            models=SimpleNamespace(check=object()), registry=None)
    finally:
        storymap.arc_evidence = orig
    assert [c for c, _, _ in seen["extra"]] == ["hb1:1:0", "hb1:1:1", "hb1:2:0"]
    assert not out.standing


# --- a course (timeline, everything about someone) is told as periods ------------------------

def _scene(i: int, chapter: int, text: str = "A thing happens", who=("h_mira",)):
    return Beat(id=f"c{i}", book_id="hb1", chapter_seq=chapter, chunk_id=f"hb1:{chapter}:{i}",
                entities=("Mira",) * len(who), entity_ids=tuple(who), kind="action",
                text=text, quote="q")


def test_a_question_for_a_course_is_found_by_its_words() -> None:
    for q in ("the complete timeline of Mira Cole", "tell me everything about Mira",
              "Mira's life story", "list her scenes in chronological order",
              "what is all about Mira"):
        assert storymap.asks_course(q), q
    for q in ("Who is Mira really?", "Where did Mira meet Ren?", "Why did Ren leave?"):
        assert not storymap.asks_course(q), q


def test_the_subject_s_own_beats_are_those_that_name_it_by_a_name_the_reader_knows() -> None:
    from lore.query.identity import named_beats
    beats = [_scene(1, 1, "Mira Cole waits"), _scene(2, 2, "The baroness frowns"),
             _scene(3, 3, "Mira Cole leaves", who=("h_other",)), _scene(4, 4, "Madame Cole sings")]
    got = named_beats(beats, "h_mira", ["Mira Cole", "Madame Cole"])
    assert [b.id for b in got] == ["c1", "c4"]  # the baroness is no linked name; c3 is another's


def test_a_scene_list_is_thinned_evenly_keeping_its_first_and_last() -> None:
    ids = [f"b{i}" for i in range(1000)]
    got = storymap.sampled(ids, 50)
    assert len(got) == 50 and got[0] == "b0" and got[-1] == "b999" and got == sorted(
        got, key=lambda s: int(s[1:]))
    assert storymap.sampled(ids[:5], 50) == ids[:5]


def test_the_selection_prompt_asks_a_course_for_periods_and_lists_the_scenes() -> None:
    from types import SimpleNamespace
    story = SimpleNamespace(text="MAPTEXT", thinned=False)
    plain = storymap.selection_prompt("Where?", story)
    assert "consecutive stretches" not in plain
    asked = storymap.selection_prompt("the timeline of Mira", story, course=True,
                                      scenes=["b1", "b9"], subject="Mira")
    assert "consecutive stretches" in asked and "never themes" in asked
    assert "b1, b9" in asked and "Mira's own scenes, first to last" in asked


def _arc(heading, *beats):
    return storymap.Arc(heading, heading.lower(), tuple(beats))


def test_planned_periods_stay_and_are_put_in_story_order() -> None:
    b = [_scene(i, i) for i in range(1, 7)]
    order = {x.id: i for i, x in enumerate(b)}
    got = storymap.course_periods([_arc("Late", b[4], b[3], b[5]), _arc("Early", b[1], b[0], b[2])],
                                  order)
    assert [a.heading for a in got] == ["Early", "Late"]
    assert [x.id for x in got[0].beats] == ["c1", "c2", "c3"]


def test_themes_that_span_the_story_are_cut_into_stretches_in_order() -> None:
    b = [_scene(i, i) for i in range(1, 13)]
    order = {x.id: i for i, x in enumerate(b)}
    themes = [_arc("Her money", b[0], b[4], b[8], b[11]), _arc("Her marriage", b[1], b[5], b[9]),
              _arc("Her secret", b[2], b[3], b[6], b[7], b[10])]
    got = storymap.course_periods(themes, order)
    assert len(got) == 3
    flat = [x.id for a in got for x in a.beats]
    assert flat == [x.id for x in b]  # every beat once, in story order, no overlap
    assert len({a.heading for a in got}) == 3


def test_a_stretch_the_plan_left_out_is_put_back_from_the_subject_s_beats() -> None:
    """The plan told chapters 10 to 12 and 40 to 42; the subject's first scene
    (chapter 2), her last (chapter 60) and a middle stretch (chapter 25) were
    left out: each joins the period it falls in (the first and last, the nearest)."""
    told = [_scene(i, ch) for i, ch in enumerate((10, 11, 12), 1)]
    later = [_scene(i, ch) for i, ch in enumerate((40, 41, 42), 4)]
    first, middle, last = _scene(7, 2), _scene(8, 25), _scene(9, 60)
    near = _scene(10, 11)  # the same chapter as one told: no stretch is missing
    allb = sorted([*told, *later, first, middle, last, near], key=lambda x: x.chapter_seq)
    order = {x.id: i for i, x in enumerate(allb)}
    arcs = storymap.course_periods([_arc("Start", *told), _arc("End", *later)], order)
    theme = _arc("Her secret", near)  # a thread's section is no period; it tells c10
    got = storymap.course_covered([*arcs, theme], [first, *told, middle, near, *later, last],
                                  order, {"Start", "End"})
    held = {a.heading: [x.id for x in a.beats] for a in got}
    assert "c7" in held["Start"] and held["Start"][0] == "c7"  # the earliest, ahead of the rest
    assert "c9" in held["End"] and held["End"][-1] == "c9"  # the latest, at the end
    assert "c8" in held["Start"]  # chapter 25: it falls in the first period
    assert "c10" not in held["Start"] + held["End"] and held["Her secret"] == ["c10"]


def test_the_subject_is_the_entity_whose_names_cover_most_of_the_question() -> None:
    """A trace case: "mme danglars (hermine)" named the banker first (his surname
    is among her words), but the wife's names cover more of the question."""
    from types import SimpleNamespace
    def beat(i, name, eid):
        return Beat(id=f"q{i}", book_id="hb1", chapter_seq=i, chunk_id=f"hb1:{i}:0",
                    entities=(name,), entity_ids=(eid,), kind="action", text="t", quote="q")
    story = SimpleNamespace(beats=(beat(1, "M. Vane", "h_husband"), beat(2, "Madame Vane", "h_wife"),
                                   beat(3, "Hermine", "h_wife")))
    got = storymap.question_subject(story, ["h_husband", "h_wife"], "timeline of mme vane (hermine)")
    assert got[0] == "h_wife" and "Hermine" in got[1]
    assert storymap.question_subject(story, ["h_husband"], "who is vane?")[0] == "h_husband"
    assert storymap.question_subject(story, ["h_gone"], "who?") is None


def test_one_person_held_as_two_entities_is_found_under_both_names_the_question_uses() -> None:
    from types import SimpleNamespace
    def beat(i, name, eid):
        return Beat(id=f"q{i}", book_id="hb1", chapter_seq=i, chunk_id=f"hb1:{i}:0",
                    entities=(name,), entity_ids=(eid,), kind="action", text="t", quote="q")
    story = SimpleNamespace(beats=(beat(1, "M. Vane", "h_husband"), beat(2, "Madame Vane", "h_wife"),
                                   beat(3, "Hermine", "h_given"), beat(4, "Ren", "h_ren")))
    got = storymap.question_subjects(story, ["h_husband", "h_wife", "h_given", "h_ren"],
                                     "the timeline of madame vane (hermine)")
    assert [g[0] for g in got] == ["h_wife", "h_given"]  # not the husband, not Ren
