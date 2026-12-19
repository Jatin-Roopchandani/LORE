"""Family grouping: which of the names that share a surname are one person.

Name and title rules cannot settle a family. "General Morcerf", "The Count of
Morcerf" and "Fernand Mondego, Vicomte de Morcerf" are one man whose title
changes over the story, and "Viscount Albert de Morcerf" is his son; no
surface rule can tell the first from the second. So the book's families are
collected after the load (the entities that share a surname once titles and
particles are stripped), ONE question is asked per family with each member's
names and a few sentences where it appears, and the answer is checked by code
before anything is merged:

- every member sits in exactly one group, and no group names an unknown one;
- no group mixes two genders (`titles`);
- no group joins two members the book's own edges relate as kin (a daughter
  and her mother), or a description ("Villefort's wife") and its owner.

A refused answer leaves the family as it is. Answers are cached by the
family's content, like the other disambiguation answers, so a rebuild with
nothing changed asks nothing.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from lore.resolve.normalize import normalize_name
from lore.resolve.synonyms import Edge, Entity, _named_in, _spread, _story_key
from lore.resolve.titles import TITLES, TITLE_WORDS, leading_title_names

log = logging.getLogger(__name__)

SNIPPETS = 3
SNIPPET_CHARS = 200
MAX_MEMBERS = 30
MAX_ALIASES = 6
# About 6k tokens of prompt: members shed snippets, then aliases, to fit.
PROMPT_CHARS = 22000

_POSSESSIVE = re.compile(r"['’]s\b")
_PARTICLES = frozenset({
    "de", "du", "des", "of", "von", "van", "der", "den", "di", "da", "del", "della",
    "la", "le", "les", "el", "al", "the", "and", "d", "l", "y", "zu", "af", "av",
})
_ROMAN = re.compile(r"[IVXLCDM]+")
_SENTENCE = re.compile(r"[^.!?]*[.!?]+[\"”’]?|[^.!?]+$")
# A predicate that says two people are kin: one cannot be the other.
_KIN = re.compile(
    r"(?:^|[^a-z])(father|mother|son|daughter|wife|husband|brother|sister|spouse|"
    r"married|marries|parent|child|children|grandfather|grandmother|grandson|"
    r"granddaughter|grandchild|uncle|aunt|nephew|niece|cousin|sibling|betrothed|"
    r"fianc[eé]e?|engaged|widow|widower|stepfather|stepmother|stepson|stepdaughter|"
    r"mother[_ ]in[_ ]law|father[_ ]in[_ ]law|family)(?:$|[^a-z])")


@dataclass(frozen=True)
class Member:
    id: str
    name: str
    aliases: tuple[str, ...] = ()
    snippets: tuple[str, ...] = ()


@dataclass(frozen=True)
class FamilyQuestion:
    """Which of these names, which share a surname, are one person?"""

    book_id: str
    surname: str
    members: tuple[Member, ...]

    @property
    def key(self) -> str:
        parts = ["family", self.book_id, self.surname]
        for member in sorted(self.members, key=lambda m: m.id):
            parts += [member.id, *sorted(member.aliases)]
        return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()

    def as_dict(self) -> dict:
        return {"book_id": self.book_id, "surname": self.surname,
                "members": [{"id": m.id, "name": m.name, "aliases": list(m.aliases),
                             "snippets": list(m.snippets)} for m in self.members]}

    @classmethod
    def from_dict(cls, raw: dict) -> "FamilyQuestion":
        return cls(str(raw["book_id"]), str(raw["surname"]), tuple(
            Member(str(m["id"]), str(m["name"]), tuple(str(a) for a in m.get("aliases") or ()),
                   tuple(str(s) for s in m.get("snippets") or ()))
            for m in raw["members"]))


# --------------------------------------------------------------------------
# collecting families


# "the favorite attendant of Madame Danglars": lower-case words, "of", a name.
_OF_OWNER = re.compile(r"^(?:the\s+)?(?:[a-z][\w'’-]*\s+){1,4}of\s+(\S.*)$")


def possessive_owner(raw: str) -> str | None:
    """"Madame de Villefort" for "Madame de Villefort's son" or "the nurse of
    Madame de Villefort"; None for a name that is not such a description."""
    found = _POSSESSIVE.search(raw)
    if found:
        return raw[:found.start()].strip()
    of = _OF_OWNER.match(raw.strip())
    return of.group(1).strip() if of and of.group(1)[:1].isupper() else None


def surname_of(raw: str) -> str | None:
    """The family name of a surface form: the last word of the person's name
    (a possessive description takes its owner's), titles and particles
    stripped; None when the form carries no such word."""
    owner = possessive_owner(raw)
    tokens = normalize_name(owner if owner is not None else raw).split()
    while tokens and tokens[-1] in _PARTICLES:
        tokens.pop()
    if not tokens:
        return None
    last = tokens[-1]
    if len(last) < 2 or last in TITLE_WORDS or last in _PARTICLES:
        return None
    # A family name is capitalised where the book writes it ("the fisherman"
    # is a common noun), and a numeral after a king's name is no surname.
    written = [w for w in re.findall(r"[^\W\d_]+", owner if owner is not None else raw)
               if w.casefold() == last]
    if not any(w[:1].isupper() for w in written) \
            or any(w.isupper() and _ROMAN.fullmatch(w) for w in written):
        return None
    return last


def _titles_of(names: Iterable[str]) -> frozenset[str]:
    """The titles an entity's own surface forms carry. A possessive
    description's title is its owner's, so it adds none."""
    found: set[str] = set()
    for name in names:
        if possessive_owner(name) is None:
            found |= leading_title_names(name)
    return frozenset(found)


def genders_of(names: Iterable[str]) -> frozenset[str]:
    return frozenset(g for c in _titles_of(names)
                     if (t := TITLES.get(c)) and (g := t.gender))


def is_kin_predicate(predicate: str) -> bool:
    return bool(_KIN.search(re.sub(r"[_\-]+", " ", predicate.casefold())))


def kin_pairs(edges: Iterable[Edge]) -> frozenset[frozenset[str]]:
    """The entity pairs the book's edges say are kin (or married, betrothed)."""
    return frozenset(frozenset({e.subject, e.object}) for e in edges
                     if e.subject != e.object and is_kin_predicate(e.predicate))


def _owner_is(owner: str | None, member: Entity) -> bool:
    """Whether `member` is the person a possessive description belongs to."""
    if not owner:
        return False
    # The member's own name only: a person's entity also answers to a bare
    # surname alias ("villefort"), which says nothing about who is meant.
    return normalize_name(member.name) == normalize_name(owner)


def conflict(a: Entity, b: Entity, kin: frozenset[frozenset[str]]) -> str | None:
    """Why `a` and `b` cannot be one person, or None."""
    ga, gb = genders_of((a.name, *a.names)), genders_of((b.name, *b.names))
    if ga and gb and ga.isdisjoint(gb):
        return f"{a.name} / {b.name}: different genders"
    if frozenset({a.id, b.id}) in kin:
        return f"{a.name} / {b.name}: related in the book"
    if _owner_is(possessive_owner(a.name), b) or _owner_is(possessive_owner(b.name), a):
        return f"{a.name} / {b.name}: a description and its owner"
    return None


def _sentences(text: str) -> list[str]:
    return [" ".join(s.split()) for s in _SENTENCE.findall(text) if s.strip()]


def _evidence(edges: Iterable[Edge]) -> dict[str, list[tuple[tuple, str]]]:
    found: dict[str, list[tuple[tuple, str]]] = {}
    for edge in sorted(edges, key=lambda e: (_story_key(e.chunk_id), e.evidence)):
        sentence = " ".join(edge.evidence.split())
        if sentence:
            for eid in {edge.subject, edge.object}:
                found.setdefault(eid, []).append((_story_key(edge.chunk_id), sentence))
    return found


def _forms(entity: Entity) -> list[str]:
    return [re.sub(r"^(?:the|a|an)\s+", "", n.strip(), flags=re.IGNORECASE)
            for n in (entity.name, *entity.names)]


def _snippets(entity: Entity, evidence: Mapping[str, list], chunks: Sequence[tuple[str, str]]
              ) -> tuple[str, ...]:
    seen: list[str] = []
    for _key, sentence in evidence.get(entity.id, []):
        if sentence not in seen:
            seen.append(sentence)
    forms = _forms(entity)
    named = [s for s in seen if _named_in(forms, s)]
    if len(named) < SNIPPETS:
        # the extraction's evidence is short; the text itself names the form too
        for _chunk_id, text in chunks:
            if len(named) >= SNIPPETS * 3:
                break
            if _named_in(forms, text):
                named += [s for s in _sentences(text)
                          if _named_in(forms, s) and s not in named][:1]
    picked = _spread(named, SNIPPETS)
    if len(picked) < SNIPPETS:
        picked += _spread([s for s in seen if s not in named], SNIPPETS - len(picked))
    return tuple(s[:SNIPPET_CHARS] for s in picked)


def worth_asking(members: Sequence[Entity], kin: frozenset[frozenset[str]]) -> bool:
    """Whether any two members could be one person: a family whose every pair
    is ruled out by code (another gender, kin, a description and its owner)
    has nothing for a judge to decide."""
    return any(conflict(a, b, kin) is None
               for i, a in enumerate(members) for b in members[i + 1:])


def families_for(book_id: str, entities: Iterable[Entity], edges: Iterable[Edge],
                 chunks: Sequence[tuple[str, str]] = ()) -> list[FamilyQuestion]:
    """One question per family of Character entities (at least two)."""
    edges = list(edges)
    kin = kin_pairs(edges)
    by_surname: dict[str, list[Entity]] = {}
    for entity in entities:
        if entity.kind != "Character":
            continue
        surname = surname_of(entity.name)
        if surname:
            by_surname.setdefault(surname, []).append(entity)
    weight: dict[str, int] = {}
    for edge in edges:
        for eid in (edge.subject, edge.object):
            weight[eid] = weight.get(eid, 0) + 1
    evidence = _evidence(edges)
    out = []
    for surname, family in sorted(by_surname.items()):
        # a family is people with a given name and a surname; a bare name
        # alone ("Ali", "Napoleon") shares nothing but itself
        if len(family) < 2 or not any(len(normalize_name(e.name).split()) > 1
                                      for e in family):
            continue
        family = sorted(family, key=lambda e: (-weight.get(e.id, 0), e.id))[:MAX_MEMBERS]
        if not worth_asking(family, kin):
            continue
        members = tuple(
            Member(e.id, e.name,
                   tuple(sorted({n for n in e.names if n != e.name})[:MAX_ALIASES]),
                   _snippets(e, evidence, chunks))
            for e in sorted(family, key=lambda e: e.id))
        out.append(FamilyQuestion(book_id, surname, members))
    return out


# --------------------------------------------------------------------------
# asking


def _render(question: FamilyQuestion, snippets: int, aliases: int) -> str:
    lines = []
    for number, m in enumerate(question.members, start=1):
        lines.append(f"{number}. {m.name}")
        if m.aliases[:aliases]:
            lines.append("   also written: " + "; ".join(m.aliases[:aliases]))
        for s in m.snippets[:snippets]:
            lines.append(f"   - {s}")
    return "\n".join(lines)


_PREAMBLE = """\
Below are names from one book that share the family name "{surname}". Some of \
them are different names for the SAME person (a title that changes over the \
story, a given name added or dropped, "the Count of X" and "General X"); \
others are different people of one family (a husband, his wife, their son, \
their daughter, a grandfather).

Group the names into distinct people. Rules:
- Use only the evidence below. If it does not show two names are one person, \
keep them apart.
- Every name goes in exactly one group, and a group of one is fine.
- A description such as "X's daughter" or "X's wife" stays with the person it \
describes, never with X.
- A different identity a person adopts in disguise or under an alias \
("Mr. Brown" who is secretly Mr. Green) is a separate person here: group only \
the names the book itself uses openly for the same person.
- Names of different genders, or of a parent and a child, are never one person.

Reply with JSON only, using the numbers: {{"groups": [[1, 4], [2], [3]]}}

{members}
"""


def family_prompt(question: FamilyQuestion) -> str:
    for snippets, aliases in ((SNIPPETS, MAX_ALIASES), (2, 4), (1, 3), (1, 1), (0, 0)):
        body = _render(question, snippets, aliases)
        if len(body) <= PROMPT_CHARS:
            break
    return _PREAMBLE.format(surname=question.surname, members=body)


def parse_family_answer(question: FamilyQuestion, text: str) -> list[list[str]]:
    """The groups as lists of entity ids; raises ValueError on a reply that is
    not JSON, or whose groups do not hold every member exactly once."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the reply")
    raw = json.loads(text[start:end + 1])
    groups = raw.get("groups") if isinstance(raw, dict) else None
    if not isinstance(groups, list):
        raise ValueError("no groups in the reply")
    count = len(question.members)
    seen: list[int] = []
    out: list[list[str]] = []
    for group in groups:
        if not isinstance(group, list) or not group:
            raise ValueError("a group is not a list of numbers")
        ids = []
        for number in group:
            if isinstance(number, bool) or not isinstance(number, int) \
                    or not 1 <= number <= count:
                raise ValueError(f"unknown member {number!r}")
            seen.append(number)
            ids.append(question.members[number - 1].id)
        out.append(ids)
    if sorted(seen) != list(range(1, count + 1)):
        raise ValueError("every member must be in exactly one group")
    return out


def encode_groups(groups: Sequence[Sequence[str]]) -> str:
    return json.dumps(sorted(sorted(g) for g in groups), separators=(",", ":"))


def decode_groups(value: str) -> list[list[str]] | None:
    try:
        raw = json.loads(value)
    except (TypeError, ValueError):
        return None
    if not isinstance(raw, list) or not all(
            isinstance(g, list) and all(isinstance(i, str) for i in g) for g in raw):
        return None
    return raw


async def ask_family(client, question: FamilyQuestion) -> dict[str, str]:
    """{question key: encoded groups}. Raises ValueError on an unusable reply."""
    reply = await client.generate(family_prompt(question))
    return {question.key: encode_groups(parse_family_answer(question, reply))}


# --------------------------------------------------------------------------
# applying


@dataclass
class FamilyOutcome:
    merged: dict[str, list[str]]
    refused: list[tuple[str, str]]   # (surname, reason)
    applied: int = 0


def validate_groups(groups: Sequence[Sequence[str]], question: FamilyQuestion,
                    entities: Mapping[str, Entity], kin: frozenset[frozenset[str]]
                    ) -> str | None:
    """Why the whole answer must be refused, or None."""
    ids = [m.id for m in question.members]
    flat = [i for g in groups for i in g]
    if sorted(flat) != sorted(ids):
        return "members missing, repeated or unknown"
    if any(i not in entities for i in flat):
        return "a member is no longer an entity"
    for group in groups:
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                why = conflict(entities[a], entities[b], kin)
                if why:
                    return why
    return None


def plan_family(question: FamilyQuestion, answer: str | None,
                entities: Mapping[str, Entity], edges: Iterable[Edge],
                weight: Mapping[str, int] | None = None,
                *, kin: frozenset[frozenset[str]] | None = None
                ) -> tuple[dict[str, list[str]], str | None]:
    """({canonical id: ids folded into it}, refusal reason)."""
    if not answer:
        return {}, None
    groups = decode_groups(answer)
    if groups is None:
        return {}, "unreadable cached answer"
    kin = kin_pairs(edges) if kin is None else kin
    why = validate_groups(groups, question, entities, kin)
    if why:
        return {}, why
    weight = weight or {}
    merged: dict[str, list[str]] = {}
    for group in groups:
        if len(group) > 1:
            canonical = min(group, key=lambda e: (-weight.get(e, 0), e))
            merged[canonical] = sorted(set(group) - {canonical})
    _attach_bare_surname(question, groups, merged, entities, kin, weight)
    return merged, None


# A bearer must outweigh every other by this factor to take a bare surname.
DOMINANCE = 2


def _attach_bare_surname(question: FamilyQuestion, groups, merged: dict[str, list[str]],
                         entities: Mapping[str, Entity], kin, weight: Mapping[str, int]) -> None:
    """The bare surname ("Vole") left alone by the answer takes the family's
    dominant bearer, like a bare given name (lore/resolve/given_names.py): the
    book says "Vole" of someone, and one person says it far more than any
    other. Only a bearer without a title (a titled "Madame Vole" is a woman,
    the bare name may be her husband), no description, not related to it in the
    book, and only when it outweighs every other bearer DOMINANCE to one;
    otherwise the name stays its own entity."""
    alone = [g[0] for g in groups if len(g) == 1
             and normalize_name(entities[g[0]].name).split() == [question.surname]]
    if len(alone) != 1:
        return
    bare = alone[0]
    bearers = {}
    for group in groups:
        if group == [bare]:
            continue
        head = min(group, key=lambda e: (-weight.get(e, 0), e))
        bearers[head] = sum(weight.get(e, 0) for e in group)
    heads = sorted(bearers, key=lambda e: (-bearers[e], e))
    if not heads:
        return
    top = heads[0]
    entity = entities[top]
    if (any(leading_title_names(n) for n in (entity.name, *entity.names))
            or possessive_owner(entity.name) is not None
            or conflict(entities[bare], entity, kin)
            or any(bearers[top] < DOMINANCE * bearers[o] for o in heads[1:])):
        return
    merged.setdefault(top, [])
    merged[top] = sorted(set(merged[top]) | {bare})
