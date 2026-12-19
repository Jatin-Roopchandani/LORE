"""What an answer shows must be what it cites, and its shape follows the question.

Pure functions of lore/query: a section's subtitle only when the section's own
cited text supports it (deep.supported_title); sections that share a heading are
one; a timeline section tells every beat of a scene its plan named one beat of;
a reading the answer already states, or that only links names the reader has met
as one person, is dropped; and a question about a selected passage finds that
passage and its scene (passage.py). Invented text throughout.
"""
import sqlite3

from lore.beats.store import Beat
from lore.query import passage
from lore.query.deep import supported_title
from lore.query.models import Claim, ProseSentence
from lore.query.storymap import (Arc, already_stated, merge_same_heading, with_scenes)


def sentence(text: str) -> ProseSentence:
    return ProseSentence(text=text, claims=(1,), passages=(1,))


def claim(text: str, quote: str = "") -> Claim:
    return Claim(text=text, passage=1, quote=quote or text)


def beat(i: int, chunk: str) -> Beat:
    return Beat(id=f"b{i}", book_id="bk", chapter_seq=1, chunk_id=chunk, entities=("Mara",),
                kind="action", text=f"beat {i}", quote="")


# --- the subtitle -------------------------------------------------------------------

def test_a_title_the_section_cites_is_shown():
    prose = [sentence("Mara Cole sells the lamp at the market and pays the ferryman.")]
    assert supported_title("Mara sells the lamp and pays the ferryman", prose) != ""


def test_a_title_naming_a_person_the_section_never_cites_is_hidden():
    prose = [sentence("Mara Cole is left at the asylum gate.")]
    claims = [claim("Mara is left at the gate.")]
    title = "Mara is the child of Ren Ashby and Lady Pell"
    assert supported_title(title, prose, claims) == ""


def test_a_title_with_a_cause_the_section_never_states_is_hidden():
    prose = [sentence("The count tells the guests the dead man was a convict.")]
    title = "Andrea is blackmailed, leading to his exposure at the count's dinner party"
    assert supported_title(title, prose) == ""


def test_a_title_is_judged_on_the_claims_and_quotes_behind_the_prose_too():
    claims = [claim("Ren leaves.", "Ren leaves by the north road for Calder")]
    assert supported_title("Ren leaves by the north road", [], claims) != ""


def test_accents_and_possessives_do_not_hide_a_supported_title():
    prose = [sentence("Mercédès's vow is that she will love him until she dies.")]
    assert supported_title("Mercédès vows to love him until she dies", prose) != ""


# --- headings ------------------------------------------------------------------------

def test_sections_with_one_heading_are_one_section_with_all_their_beats():
    b1, b2, b3 = beat(1, "c:1:0"), beat(2, "c:1:1"), beat(3, "c:1:2")
    order = {"b1": 0, "b2": 1, "b3": 2}
    arcs = [Arc("Fernand's love", "first", (b3,)), Arc("Other", "x", (b2,)),
            Arc("fernand's  Love", "second", (b1,), extra=(("c:9:0", "bk", 9),))]
    merged = merge_same_heading(arcs, order)
    assert [a.heading for a in merged] == ["Fernand's love", "Other"]
    assert [b.id for b in merged[0].beats] == ["b1", "b3"]
    assert merged[0].focus == "first" and merged[0].extra == (("c:9:0", "bk", 9),)


# --- a timeline tells the scene ---------------------------------------------------------

def test_a_timeline_section_is_given_the_unplanned_beats_of_its_scene():
    planned, lead, other = beat(2, "c:5:1"), beat(1, "c:5:1"), beat(9, "c:7:0")
    story = [lead, planned, beat(3, "c:5:2"), other]
    arcs = with_scenes([Arc("The contract", "f", (planned,))], story)
    assert [b.id for b in arcs[0].beats] == ["b1", "b2"]


def test_a_beat_another_section_holds_stays_there():
    a, b = beat(1, "c:5:1"), beat(2, "c:5:1")
    arcs = with_scenes([Arc("one", "", (a,)), Arc("two", "", (b,))], [a, b])
    assert [x.id for x in arcs[0].beats] == ["b1"] and [x.id for x in arcs[1].beats] == ["b2"]


# --- readings --------------------------------------------------------------------------

KNOWN = ["Benedetto", "Andrea Cavalcanti"]


def test_a_reading_only_linking_names_the_reader_has_met_as_one_person_is_stated():
    text = ("The story strongly suggests that the criminal Benedetto and the nobleman "
            "Andrea Cavalcanti are the same person.")
    assert already_stated(text, [], KNOWN)


def test_a_reading_bringing_a_new_name_is_not_stated():
    text = "The story suggests that Benedetto is the child of Villefort."
    assert not already_stated(text, [], KNOWN)


def test_a_reading_the_claims_already_state_is_stated():
    text = "The story suggests that the lamp seller Mara crossed the river at night."
    claims = [claim("Mara the lamp seller crossed the river at night.")]
    assert already_stated(text, claims, [])


# --- a question about a selected passage --------------------------------------------------

QUOTE = "Fernand let fall his head like a defeated man, and sighed like a groan"
ASKED = f'About this passage (Ch 3 of Some Book): "{QUOTE}" \u2014 why is fernand sad here'


def test_the_selected_passage_is_read_from_the_question():
    assert passage.passage_quote(ASKED) == QUOTE
    assert passage.passage_quote("why is fernand sad here") is None


def test_the_scene_is_the_passage_that_holds_the_quote_and_its_neighbours():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE chunks (id TEXT, book_id TEXT, chapter_seq INT)")
    conn.executemany("INSERT INTO chunks VALUES (?, 'bk', 3)", [(f"bk:3:{i}",) for i in range(6)])
    rows = [{"chunk_id": "bk:3:9", "text": "Something about a ship and its cargo."},
            {"chunk_id": "bk:3:3", "text": f"Then {QUOTE}. And Mercedes answered."}]
    assert [c for c, _, _ in passage.scene(conn, rows, QUOTE)] == ["bk:3:2", "bk:3:3", "bk:3:4"]
    assert passage.scene(conn, rows[:1], QUOTE) == []


def test_the_scene_ranks_first_in_every_part():
    lists = passage.ranked_first([{"a": 0.9, "b": 0.2}, {"a": 0.5}], ["b"])
    assert max(lists[0], key=lists[0].get) == "b" and max(lists[1], key=lists[1].get) == "b"
