"""The title model (lore/resolve/titles.py): spellings, compatibility,
compound names, "née" clauses, and the resolver's use of them. Invented
names only."""
import pytest

from lore.resolve.entityhood import is_probable_entity
from lore.resolve.normalize import leading_titles, normalize_name
from lore.resolve.resolver import Mention, resolve_mentions
from lore.resolve.titles import is_compound_person, split_maiden, titles_conflict


@pytest.mark.parametrize("raw,expected", [
    ("Baron Velmor", "velmor"),
    ("M. Velmor", "velmor"),
    ("Monsieur Velmor", "velmor"),
    ("Madame la Baronne Velmor", "velmor"),
    ("Mlle. Ysolde Velmor", "ysolde velmor"),
    ("M. de Quillan", "de quillan"),
    ("M. le Comte de Quillan", "de quillan"),
    ("Contessa Velmor", "velmor"),
    ("Herr Doktor Velmor", "velmor"),
    ("Señor Velmor", "velmor"),
    ("Larry King", "larry king"),
    ("Baron", "baron"),
    ("the Baroness", "baroness"),
    ("La Carconte", "la carconte"),
])
def test_normalize_strips_every_leading_title(raw, expected):
    assert normalize_name(raw) == expected


def test_single_letter_m_is_a_title_only_as_m_dot_before_a_name():
    assert normalize_name("M. Velmor") == "velmor"
    assert normalize_name("M Velmor") == "m velmor"        # no dot: an initial
    assert normalize_name("Ann M. Velmor") == "ann m velmor"   # never mid-name
    assert normalize_name("M. and") == "m and"             # no name follows
    assert leading_titles("M. Velmor") == {"mr"}
    assert leading_titles("M Velmor") == frozenset()


def test_a_name_that_is_only_titles_keeps_them():
    assert normalize_name("Madame la Baronne") == "madame la baronne"
    assert leading_titles("Madame la Baronne") == frozenset()


@pytest.mark.parametrize("a,b,conflict", [
    ("Baron Velmor", "M. Velmor", False),               # civil and noble, one gender
    ("Baronne Velmor", "Madame Velmor", False),
    ("Baron Velmor", "Baronne Velmor", True),           # genders differ
    ("M. Velmor", "Madame Velmor", True),
    ("Madame Velmor", "Mademoiselle Velmor", True),     # mother and daughter
    ("Mrs. Velmor", "Miss Velmor", True),
    ("Captain Velmor", "Major Velmor", True),           # two offices
    ("Major Velmor", "Mr. Velmor", True),               # office and civil
    ("Captain Velmor", "Miss Velmor", True),
    ("Count Velmor", "Vicomte Velmor", True),           # two noble ranks
    ("Comte Velmor", "Count Velmor", False),
    ("Doctor Velmor", "Dr. Velmor", False),
    ("Mme Velmor", "Madame Velmor", False),
    ("Velmor", "Madame Velmor", False),                 # untitled conflicts with nothing
    ("Velmor", "Baron Velmor", False),
    ("Mademoiselle Velmor", "Baronne Velmor", True),
])
def test_title_compatibility(a, b, conflict):
    assert titles_conflict(leading_titles(a), leading_titles(b)) is conflict


@pytest.mark.parametrize("name,expected", [
    ("M. and Madame Velmor", True),
    ("Mr. and Mrs. Velmor", True),
    ("Lord and Lady Velmor", True),
    ("Captain Velmor & Mrs. Quillan", True),
    ("Monsieur et Madame Velmor", True),
    ("Mr. Velmor", False),
    ("Pride and Prejudice", False),
    ("King and Queen Inn", False),
    ("Saint Anne and Saint Paul", False),
])
def test_compound_people(name, expected):
    assert is_compound_person(name) is expected


def test_a_compound_is_not_an_entity_but_a_single_person_is():
    assert not is_probable_entity("M. and Madame Velmor")
    assert is_probable_entity("Madame Velmor")


def test_maiden_name_clause():
    assert split_maiden("Baronne Velmor, née Ysolde de Quillan") == (
        "Baronne Velmor", "Ysolde de Quillan")
    assert split_maiden("Mrs. Velmor (born Ysolde Quillan)") == (
        "Mrs. Velmor", "Ysolde Quillan")
    assert split_maiden("Madame Velmor") is None


async def _embed(texts):
    return [[0.0, 0.0, 1.0] for _ in texts]


async def _never(canonical, mention):
    return False


def _mentions(*names):
    return [Mention(n, "Character", "b1", f"{n} appears.") for n in names]


def _groups(result, *names):
    ids = {n: result.mention_map[(n, "Character", "b1")] for n in names}
    return sorted(sorted(n for n in names if ids[n] == i) for i in set(ids.values()))


@pytest.mark.asyncio
async def test_one_family_resolves_to_a_man_a_wife_and_a_daughter():
    names = ["Baron Velmor", "M. Velmor", "Monsieur Velmor",
             "Baronne Velmor", "Madame Velmor", "Madame la Baronne Velmor",
             "Mademoiselle Velmor", "Mlle. Ysolde Velmor", "Mademoiselle Ysolde Velmor"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    assert _groups(result, *names) == [
        ["Baron Velmor", "M. Velmor", "Monsieur Velmor"],
        ["Baronne Velmor", "Madame Velmor", "Madame la Baronne Velmor"],
        ["Mademoiselle Velmor", "Mademoiselle Ysolde Velmor", "Mlle. Ysolde Velmor"],
    ]


@pytest.mark.asyncio
async def test_the_bare_surname_of_three_people_joins_none_of_them():
    names = ["Baron Velmor", "Madame Velmor", "Mademoiselle Velmor", "Velmor"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    bare = result.mention_map[("Velmor", "Character", "b1")]
    for other in names[:3]:
        assert result.mention_map[(other, "Character", "b1")] != bare


@pytest.mark.asyncio
async def test_a_maiden_clause_does_not_pull_in_a_man_of_that_name():
    names = ["Baronne Velmor, née Ysolde de Quillan", "Baronne Velmor",
             "M. de Quillan"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    ids = [result.mention_map[(n, "Character", "b1")] for n in names]
    assert ids[0] == ids[1] != ids[2]
    wife = next(e for e in result.entities if e.id == ids[0])
    assert "ysolde de quillan" in wife.aliases


@pytest.mark.asyncio
async def test_father_and_son_of_different_ranks_stay_apart():
    names = ["Count Velmor", "Vicomte Velmor", "Comte Velmor"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    assert _groups(result, *names) == [["Comte Velmor", "Count Velmor"], ["Vicomte Velmor"]]


@pytest.mark.asyncio
async def test_a_given_name_joins_the_maiden_name_clause_but_not_her_father():
    names = ["Baronne Velmor, née Ysolde de Quillan", "Madame Velmor", "Ysolde",
             "M. de Quillan"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    ids = {n: result.mention_map[(n, "Character", "b1")] for n in names}
    assert ids[names[0]] == ids["Madame Velmor"] == ids["Ysolde"] != ids["M. de Quillan"]


@pytest.mark.asyncio
async def test_a_short_titled_form_and_a_given_name_meet_in_the_full_name():
    names = ["Mademoiselle Velmor", "Ysolde", "Mademoiselle Ysolde Velmor", "Baron Velmor"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    assert _groups(result, *names) == [
        ["Baron Velmor"], ["Mademoiselle Velmor", "Mademoiselle Ysolde Velmor", "Ysolde"]]


@pytest.mark.asyncio
async def test_a_description_is_no_rival_of_a_titled_short_name():
    names = ["Mademoiselle Velmor", "Mademoiselle Ysolde Velmor",
             "the maid of Madame Velmor"]
    result = await resolve_mentions(_mentions(*names), _embed, _never)
    assert result.mention_map[(names[0], "Character", "b1")] == \
        result.mention_map[(names[1], "Character", "b1")]
