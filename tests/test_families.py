"""Family grouping (lore/resolve/families.py) and the two name-rule fixes it
came with. Invented names only."""
import asyncio

import pytest

from lore.resolve import families
from lore.resolve.disambiguation import DisambiguationStore
from lore.resolve.resolver import Mention, resolve_mentions
from lore.resolve.synonyms import Edge, Entity
from lore.resolve.titles import classes_overlap, title_class


def _entity(eid, name, *names):
    return Entity(eid, name, "Character", tuple(names))


def _edge(a, predicate, b, evidence="", chunk="1:1"):
    return Edge(a, predicate, b, evidence or f"{a} {predicate} {b}.", chunk)


ENTITIES = [
    _entity("g", "General Vessin", "Count Orlo of Vessin", "The Count of Vessin"),
    _entity("v", "Viscount Piers de Vessin"),
    _entity("m", "Comtesse de Vessin"),
    _entity("c", "Count Orlo of Vessin"),
]
EDGES = [_edge("v", "son of", "g"), _edge("m", "wife of", "g"), _edge("m", "mother of", "v"),
         _edge("c", "COMMANDS", "v"), _edge("g", "RIDES_WITH", "m")]


def _questions(entities=ENTITIES, edges=EDGES):
    return families.families_for("b1", entities, edges, [("1:1", "Orlo of Vessin rode out.")])


class FakeClient:
    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    async def generate(self, prompt):
        self.prompts.append(prompt)
        return self.reply


def test_a_family_is_collected_by_surname_with_evidence():
    (question,) = _questions()
    assert question.surname == "vessin"
    assert {m.id for m in question.members} == {"g", "v", "m", "c"}
    assert all(m.snippets for m in question.members)


def test_a_possessive_description_joins_its_owners_family():
    entities = [_entity("a", "Bram Hollin"), _entity("d", "Hollin’s daughter")]
    (question,) = families.families_for("b1", entities, [])
    assert {m.id for m in question.members} == {"a", "d"}


def test_a_lone_name_is_no_family():
    assert families.families_for("b1", [_entity("a", "Bram Hollin")], []) == []


def test_grouping_with_a_fake_llm_merges_one_mans_titles():
    (question,) = _questions()
    order = [m.id for m in question.members]
    group = [order.index("g") + 1, order.index("c") + 1]
    rest = [[i + 1] for i, eid in enumerate(order) if eid not in ("g", "c")]
    reply = '```json\n{"groups": %s}\n```' % ([group] + rest)
    answers = asyncio.run(families.ask_family(FakeClient(reply), question))
    merged, why = families.plan_family(
        question, answers[question.key], {e.id: e for e in ENTITIES}, EDGES)
    assert why is None
    assert sorted(sum(merged.values(), []) + list(merged)) == ["c", "g"]


def _plan(groups_by_id):
    (question,) = _questions()
    return families.plan_family(
        question, families.encode_groups(groups_by_id), {e.id: e for e in ENTITIES}, EDGES)


def test_a_gender_clash_refuses_the_whole_family():
    merged, why = _plan([["g", "m"], ["v"], ["c"]])
    assert merged == {} and "gender" in why


def test_a_missing_member_refuses():
    merged, why = _plan([["g", "c"], ["v"]])
    assert merged == {} and why


def test_a_duplicated_member_refuses():
    merged, why = _plan([["g", "c"], ["v", "g"], ["m"]])
    assert merged == {} and why


def test_an_unknown_name_in_the_reply_is_unreadable():
    (question,) = _questions()
    with pytest.raises(ValueError):
        families.parse_family_answer(question, '{"groups": [[1, 2, 3, 9]]}')
    with pytest.raises(ValueError):
        families.parse_family_answer(question, '{"groups": [[1, 2, 3]]}')


def test_a_relation_conflict_refuses():
    # the book's own edge says v is g's son: they are not one man
    merged, why = _plan([["g", "v"], ["m"], ["c"]])
    assert merged == {} and "related" in why


def test_a_description_is_not_merged_into_its_owner():
    entities = [_entity("a", "Hollin"), _entity("d", "Hollin’s daughter"),
                _entity("e", "Ada Hollin")]
    (question,) = families.families_for("b1", entities, [])
    why = families.validate_groups([["a", "d"], ["e"]], question,
                                   {e.id: e for e in entities}, frozenset())
    assert why and "owner" in why


def test_answers_are_cached_so_a_rebuild_asks_nothing(tmp_path):
    (question,) = _questions()
    store = DisambiguationStore(tmp_path)
    store.record_family(question)
    store.flush("b1")
    assert store.unanswered_families(store.pending_families()) == [question]
    store.save_family_answers({question.key: families.encode_groups(
        [[m.id] for m in question.members])})
    again = DisambiguationStore(tmp_path)
    assert again.unanswered_families(again.pending_families()) == []
    # the same book rebuilt: the same question, the same key
    assert _questions()[0].key == question.key


def test_the_prompt_keeps_a_disguise_apart_and_stays_in_budget():
    (question,) = _questions()
    prompt = families.family_prompt(question)
    assert "disguise" in prompt and "separate person" in prompt
    assert "using only" in prompt.lower() or "Use only the evidence" in prompt
    assert len(prompt) <= families.PROMPT_CHARS + 2500


def test_a_married_flag_that_is_unknown_matches_either():
    assert classes_overlap(title_class({"ms"}), title_class({"baroness"}))
    assert classes_overlap(title_class({"baroness"}), title_class({"mrs"}))
    assert not classes_overlap(title_class({"miss"}), title_class({"mrs"}))
    assert not classes_overlap(title_class({"mr"}), title_class({"mrs"}))


async def _embed(texts):
    return [[0.0, 0.0, 1.0] for _ in texts]


async def _never(canonical, mention):
    return False


@pytest.mark.asyncio
async def test_the_baroness_and_the_madame_baronne_are_one_woman():
    names = ["Baron Velmor", "Madame la Baronne Velmor", "the baroness Velmor",
             "Mademoiselle Velmor"]
    result = await resolve_mentions(
        [Mention(n, "Character", "b1", f"{n} appears.") for n in names], _embed, _never)
    ids = {n: result.mention_map[(n, "Character", "b1")] for n in names}
    assert ids["the baroness Velmor"] == ids["Madame la Baronne Velmor"]
    assert len(set(ids.values())) == 3


@pytest.mark.asyncio
async def test_possessive_descriptions_of_different_relations_stay_apart():
    names = ["Hollin’s daughter", "Hollin’s wife", "Hollin's son"]
    result = await resolve_mentions(
        [Mention(n, "Character", "b1", "The Hollin household gathered.") for n in names],
        _embed, _never)
    assert len({result.mention_map[(n, "Character", "b1")] for n in names}) == 3


def test_common_nouns_numerals_and_bare_names_are_no_family():
    entities = [_entity("a", "a Greek fisherman"), _entity("b", "the fisherman"),
                _entity("c", "Louis XVI"), _entity("d", "Louis XVIII"),
                _entity("e", "Ali"), _entity("f", "Ali Pasha")]
    assert [q.surname for q in families.families_for("b1", entities, [])] == []


def test_an_of_description_joins_its_owners_family():
    from lore.resolve.families import possessive_owner, surname_of
    assert possessive_owner("the favorite attendant of Madame Danglars") == "Madame Danglars"
    assert surname_of("the favorite attendant of Madame Danglars") == "danglars"
    assert possessive_owner("Count of Morcerf") is None      # a title, capitalised
    assert possessive_owner("the house of the Fenzi") is None
    entities = [_entity("a", "Bram Hollin"), _entity("c", "Cara Hollin"),
                _entity("d", "the nurse of Bram Hollin")]
    [question] = families.families_for("b", entities, [])
    assert {m.id for m in question.members} == {"a", "c", "d"}


def _bare_family(extra=()):
    names = [("a", "Bram Hollin"), ("b", "Hollin"), ("c", "Cara Hollin"), *extra]
    entities = [_entity(i, n) for i, n in names]
    question = families.FamilyQuestion("b1", "hollin", tuple(
        families.Member(i, n, (), ()) for i, n in names))
    return question, {e.id: e for e in entities}


def test_a_bare_surname_left_alone_takes_the_dominant_bearer():
    question, entities = _bare_family()
    weight = {"a": 20, "b": 5, "c": 4}
    merged, why = families.plan_family(
        question, families.encode_groups([["a"], ["b"], ["c"]]), entities, [], weight)
    assert why is None and merged == {"a": ["b"]}


def test_a_bare_surname_stays_alone_without_a_clear_bearer_or_with_a_titled_one():
    question, entities = _bare_family()
    answer = families.encode_groups([["a"], ["b"], ["c"]])
    assert families.plan_family(question, answer, entities, [], {"a": 10, "c": 8})[0] == {}
    titled = {"a": _entity("a", "Madame Hollin"), "b": entities["b"], "c": entities["c"]}
    assert families.plan_family(question, answer, titled, [], {"a": 40, "b": 5, "c": 1})[0] == {}
