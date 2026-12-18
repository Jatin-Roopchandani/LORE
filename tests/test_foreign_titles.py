"""Foreign titles ("M.", "Mme", "Signora", "Herr", "Don") join names when they
are compared and no longer keep a name apart (lore/resolve/normalize.py, titles.py).

Entity ids are a hash of the normalized name, and `normalize_name` now strips
every title (it stripped only English ones before), so a name that carries a
foreign title gets a NEW id: "Mme Bo Tarn" was hashed as "mme bo tarn" and is
now "bo tarn". An existing library holds the old ids until its books are
rebuilt: Rebuild graph (lore/orchestrator/rebuild.py) loads the graph again and
every stage after the load re-keys what it stores by entity id. English-titled
names ("Mr. Ed Pike") keep their ids."""
import pytest

from lore.resolve.normalize import entity_id, leading_titles, match_name, normalize_name
from lore.resolve.resolver import Mention, resolve_mentions


async def _no_embed(texts):
    raise AssertionError("an exact-name join needs no embedding")


async def _never(canonical, mention) -> bool:
    return False


# (normalized name, entity id) as the normalizer derives them now. OLD_IDS holds
# the id a library loaded before the title model has for the same name; only
# the foreign-titled names differ, and a Rebuild graph replaces them.
LEGACY_IDS = {
    "M. Ann Vole": ("ann vole", "e73b4abca4b5b"),
    "Ann Vole": ("ann vole", "e73b4abca4b5b"),
    "Mme Bo Tarn": ("bo tarn", "e503daebea578"),
    "Signora Lia Brun": ("lia brun", "e42100df034ef"),
    "Herr Ott Kessel": ("ott kessel", "e787102a38389"),
    "Don Ruy Salas": ("ruy salas", "e746ef8013f38"),
    "Mr. Ed Pike": ("ed pike", "ef562f41b6d54"),
}
OLD_IDS = {"M. Ann Vole": "e256793b8120d", "Mme Bo Tarn": "e9f9c5f7e9f89",
           "Signora Lia Brun": "e4d320234a80d", "Herr Ott Kessel": "e967add7f1360",
           "Don Ruy Salas": "e3eb826ad02f0"}


@pytest.mark.parametrize("name", sorted(LEGACY_IDS))
def test_entity_ids_follow_the_name_without_its_title(name: str) -> None:
    normalized, legacy_id = LEGACY_IDS[name]
    assert normalize_name(name) == normalized
    assert entity_id(normalize_name(name), "Character") == legacy_id
    # Only a foreign title moves an id; an English one never did.
    if name in OLD_IDS:
        assert OLD_IDS[name] != legacy_id


@pytest.mark.asyncio
async def test_a_lone_titled_name_takes_its_untitled_id_through_resolution() -> None:
    names = ["M. Ann Vole", "Mme Bo Tarn", "Signora Lia Brun", "Herr Ott Kessel",
             "Don Ruy Salas", "Mr. Ed Pike"]
    result = await resolve_mentions(
        [Mention(n, "Character", "b1", f"{n} spoke.") for n in names], _no_embed, _never)
    assert sorted(e.id for e in result.entities) == sorted(LEGACY_IDS[n][1] for n in names)


def test_match_name_strips_foreign_titles() -> None:
    assert match_name("M. Ann Vole") == "ann vole"
    assert match_name("Mme Bo Tarn") == "bo tarn"
    assert match_name("Mademoiselle Bo Tarn") == "bo tarn"
    assert match_name("Signora Lia Brun") == "lia brun"
    assert match_name("Señor Ruy Salas") == "ruy salas"
    assert match_name("Herr Ott Kessel") == "ott kessel"
    assert match_name("M. de Vole") == "de vole"


def test_a_bare_m_is_a_title_only_as_m_dot_before_a_capital() -> None:
    assert match_name("m. ann vole") == "m ann vole"
    assert match_name("M Ann") == "m ann"
    assert match_name("M.") == "m"
    assert leading_titles("M Ann") == frozenset()


def test_a_name_that_is_only_a_title_keeps_it() -> None:
    assert match_name("Monsieur") == "monsieur"
    assert match_name("Madame") == "madame"


def test_foreign_and_english_spellings_of_one_title_are_one_title() -> None:
    assert leading_titles("Mme Vole") == leading_titles("Mrs. Vole") == {"mrs"}
    assert leading_titles("M. Vole") == leading_titles("Monsieur Vole") == {"mr"}
    assert leading_titles("Mlle Vole") == {"miss"}


@pytest.mark.asyncio
async def test_honorific_merge_of_a_foreign_title() -> None:
    result = await resolve_mentions(
        [Mention("M. Ann Vole", "Character", "b1", "M. Ann Vole bowed."),
         Mention("Ann Vole", "Character", "b1", "Ann Vole left.")],
        _no_embed, _never)
    assert len(result.entities) == 1
    entity = result.entities[0]
    # Both names normalize to one: one id, no alias record (the pre-title id
    # of "M. Ann Vole" lives on only in an unrebuilt library).
    assert entity.id == LEGACY_IDS["Ann Vole"][1]
    assert set(entity.aliases) == {"ann vole"}
    assert result.mention_map[("M. Ann Vole", "Character", "b1")] == entity.id


@pytest.mark.asyncio
async def test_different_titles_stay_two_people() -> None:
    # A husband and a wife, by name alone.
    result = await resolve_mentions(
        [Mention("M. Vole", "Character", "b1", "M. Vole bowed."),
         Mention("Mme Vole", "Character", "b1", "Mme Vole smiled.")],
        _no_embed, _never)
    assert len(result.entities) == 2


async def _orthogonal(texts):
    return [[float(i == j) for j in range(len(texts))] for i in range(len(texts))]


@pytest.mark.asyncio
async def test_a_titled_surname_folds_into_the_one_full_name_that_holds_it() -> None:
    # "Madame Vole" is "Vole" with a title; with a single Vole in the book the
    # short form folds into it (as "Mrs. Vole" always did). With two, it is
    # left to the family pass (lore/resolve/families.py).
    one = await resolve_mentions(
        [Mention("Arthur Vole", "Character", "b1", "Arthur Vole left."),
         Mention("Madame Vole", "Character", "b1", "Madame Vole waved.")],
        _orthogonal, _never)
    assert len(one.entities) == 1
    two = await resolve_mentions(
        [Mention("Arthur Vole", "Character", "b1", "Arthur Vole left."),
         Mention("Bea Vole", "Character", "b1", "Bea Vole left."),
         Mention("Madame Vole", "Character", "b1", "Madame Vole waved.")],
        _orthogonal, _never)
    assert len(two.entities) == 3
