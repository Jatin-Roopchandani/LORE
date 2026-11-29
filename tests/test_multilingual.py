"""Tests for European multilingual book processing and query language control."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from lore.db.sqlite import open_db, schema_version
from lore.ingest.matter import BACK, FRONT, STORY, Section, classify, heading_label
from lore.ingest.models import Chunk
from lore.ingest.registry import book_language, ingest_book, list_books, world_language
from lore.languages import (
    answer_language_instruction,
    answer_language_scope,
    answer_string,
    book_language_instruction,
    current_answer_language,
    detect_language,
    normalize_language,
    parse_language_tag,
)
from lore.resolve.entityhood import is_generic_name, is_probable_entity, is_table_of_contents
from lore.resolve.normalize import leading_titles, normalize_name


def test_language_tag_normalization():
    assert parse_language_tag("fr-FR") == "fr"
    assert parse_language_tag("fra") == "fr"
    assert parse_language_tag("fre") == "fr"
    assert parse_language_tag("deu") == "de"
    assert parse_language_tag("pt_BR") == "pt"
    assert parse_language_tag("nl-NL") == "nl"
    assert parse_language_tag("") is None
    assert normalize_language(None) == "en"


def test_detect_language_european_samples():
    samples = {
        "en": "It was a bright cold day in April, and the clocks were striking thirteen. They walked down the street with their coats.",
        "fr": "Aujourd'hui, maman est morte. Ou peut-être hier, je ne sais pas. Dans la ville, les gens parlaient avec lui pour tout comprendre.",
        "es": "En un lugar de la Mancha, de cuyo nombre no quiero acordarme, no ha mucho tiempo que vivía un hidalgo con su lanza y su caballo.",
        "de": "Als Gregor Samsa eines Morgens aus unruhigen Träumen erwachte, fand er sich in seinem Bett zu einem ungeheueren Ungeziefer verwandelt.",
        "it": "Nel mezzo del cammin di nostra vita mi ritrovai per una selva oscura, che la diritta via era smarrita. Questa era la sua storia.",
        "pt": "Naquele tempo, ele não sabia ainda o que estava acontecendo com a sua família, mas todos os amigos falavam sobre isso muito depois.",
        "nl": "Het was een koude avond toen hij door de straten van de stad liep met een oude tas en niet wist waar zij gebleven waren.",
    }
    for expected, text in samples.items():
        assert detect_language(text) == expected, f"failed for {expected}"
    # Metadata hint takes precedence over text heuristic.
    assert detect_language(samples["en"], hint="fr-FR") == "fr"


def test_matter_classification_european():
    sections = [
        Section(1, "Préface", "Ceci est une préface écrite par l'éditeur pour présenter l'ouvrage. " * 20),
        Section(2, "Table des matières", "Chapitre 1\nChapitre 2\nChapitre 3\nChapitre 4"),
        Section(3, "Chapitre I : Le Départ", "Jean Valjean marchait depuis le matin sur la route de Digne. " * 20),
        Section(4, "Postface", "Quelques notes historiques sur le roman et sa publication. " * 20),
    ]
    classified = classify(sections)
    assert [c.matter for c in classified] == [FRONT, FRONT, STORY, BACK]
    assert heading_label("Chapitre I : Le Départ") == "Le Départ"
    assert heading_label("Kapitel 3: Der Brief") == "Der Brief"
    assert heading_label("Capítulo IV - El Viaje") == "El Viaje"


def test_normalize_and_entityhood_multilingual():
    assert normalize_name("Monsieur Valjean", language="fr") == "valjean"
    assert normalize_name("Mme Bovary", language="fr") == "bovary"
    assert leading_titles("M. Valjean", language="fr") == frozenset({"monsieur"})
    assert normalize_name("l'Étranger", language="fr") == "étranger"
    assert normalize_name("Señor Quijote", language="es") == "quijote"
    assert normalize_name("Herr Samsa", language="de") == "samsa"
    assert normalize_name("Signor Rossi", language="it") == "rossi"

    # French pronouns / definite descriptions rejected; proper names kept.
    assert not is_probable_entity("Je", language="fr")
    assert not is_probable_entity("le narrateur", language="fr")
    assert not is_probable_entity("la maison", language="fr")
    assert not is_probable_entity("l'homme", language="fr")
    assert is_probable_entity("l'Étranger", language="fr")
    assert is_probable_entity("Jean Valjean", language="fr")
    assert is_generic_name("l'inspecteur", language="fr") is False  # elided form
    assert is_generic_name("le capitaine", language="fr") is True
    assert is_generic_name("der Mann", language="de") is True

    # Uncased scripts are never rejected solely for lacking uppercase letters.
    assert is_probable_entity("シャーロック") is True
    assert is_table_of_contents("Chapitre 1. Chapitre 2. Chapitre 3. Chapitre 4.") is True


def test_prompt_instructions_preserve_english_and_add_language():
    assert answer_language_instruction("en") == ""
    assert book_language_instruction("en") == ""
    fr_ans = answer_language_instruction("fr", quote_verbatim=True)
    assert "French" in fr_ans and "verbatim" in fr_ans
    de_book = book_language_instruction("de", quote_verbatim=True)
    assert "German" in de_book and "verbatim" in de_book
    assert answer_string("refusal", "fr") != answer_string("refusal", "en")

    assert current_answer_language() == "en"
    with answer_language_scope("es") as lang:
        assert lang == "es"
        assert current_answer_language() == "es"
    assert current_answer_language() == "en"


def test_sqlite_book_language_persistence(tmp_path: Path):
    conn = open_db(tmp_path / "catalog.db")
    try:
        assert schema_version(conn) >= 20
        chunks = [Chunk(id="b1:1:0", book_id="b1", chapter_seq=1, scene_seq=0, seq=0, text="Bonjour le monde.")]
        assert ingest_book(
            conn, book_id="b1", title="Les Misérables", author="Victor Hugo",
            source="upload", file_path="/tmp/miserables.epub", chunks=chunks,
            language="fr-FR",
        )
        assert book_language(conn, "b1") == "fr"
        books = list_books(conn)
        assert books[0]["language"] == "fr"
        assert world_language(conn, books[0]["world_id"]) == "fr"
    finally:
        conn.close()
