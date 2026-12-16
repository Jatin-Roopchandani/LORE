"""Bare given names, decided one passage at a time.

The resolver decides a name once per book: its `mention_map` is keyed by
(name, kind, book), so every passage that says "Ann" goes wherever "Ann" went.
For a bare given name that is the wrong grain. A book can hold two people who
share one: an "Ann Tarn" named in full in one part of the story and an "Ann
Vole" in another, or a man called only "Ann" in one scene who is neither. The
resolver's ambiguity rule refuses the bare name when it nests inside two full
names (and `synonyms.ambiguous_entities` keeps it out of the synonym merges),
which keeps the people apart but leaves every "Ann" attached to no one; and
when only one full name holds it, the subset rule hands every "Ann" in the
book to that one person, wherever it was said.

So, after the resolver and the synonym answers, each bare given name is
decided where it is said. Its candidates are the book's people with a full
name that begins with it (same kind, no conflicting title):

1. A nearby passage (the same one, or NEAR either side in its chapter) names
   exactly one candidate by another of its names: that one. Two named there:
   the nearer, or rule 3 when they are as near.
2. Else exactly one candidate is named in the chapter: that one.
3. Else the mention joins the group of the same name in the same chapter, and
   the group gets ONE question for the disambiguation path
   (lore/resolve/disambiguation.py: recorded on load, asked in a batch by the
   disambiguate stage, cached): the name, two or three of the group's
   passages, and every candidate, or none. An answer applies to every
   undecided mention of that name in that chapter. A book spends at most
   `question_budget` such questions, on the largest groups first.

A mention is never left floating. Until its group is answered, and when the
group is not asked (over budget, or no store), it goes to the candidate the
resolver gave that name at book level, as it did before this module existed,
or else to the candidate with the most anchors in the book. Only an answer
that is explicitly "none" attaches it to no one.

A word that closes at least as many full names as it opens in the book (a
surname, as in "Ann Vole" and "Vole senior") is not a given name, however it
sits in one person's other names; the resolver keeps its book-level decision.

There is no rule by the span of a person's part in the story: measured on a
long novel, one in five of the mentions it attached belonged to someone else
(a minor figure who shares the name, or a relative who shares the house name),
so a chapter that names no candidate is left to the question.

A mention explicitly refused stays with the bare name's own entity when the
resolver kept one (it refused the name as ambiguous), or else goes to a new
entity for the bare name, minted at the next free id of that name's
collision chain (`resolver.disambiguated_entity_id`), so no existing id moves.

A capitalised word the text mostly writes after an article ("the Count", "the
Dragon") is a title or a role, never a given name. Nothing here knows a book,
a name or a language.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from lore.resolve.disambiguation import Candidate, Question
from lore.resolve.normalize import leading_titles, match_name, normalize_name
from lore.resolve.titles import titles_conflict
from lore.resolve.resolver import (
    AliasRecord,
    CanonicalEntity,
    ResolutionResult,
    disambiguated_entity_id,
    display_name,
    is_bare_title,
    is_description_shaped,
    name_tokens,
)

logger = logging.getLogger(__name__)

KIND = "Character"
# Passages either side of a mention (same chapter) that count as nearby.
NEAR = 2
# A word written after "the", "a" or "an" at least this share of the times it
# is capitalised in the book is a title or a role, not a given name.
ROLE_SHARE = 0.2
# The passage excerpt a question shows: the sentence naming the person and the
# ones either side, at most this many characters.
EXCERPT_CHARS = 600

BY_PASSAGE, BY_CHAPTER, BY_ANSWER, BY_DEFAULT = "passage", "chapter", "answer", "default"
# Passages shown per question, and the characters each one may take.
QUESTION_PASSAGES = 3
PASSAGE_CHARS = 300


@dataclass(frozen=True)
class Occurrence:
    """One surface name of one kind in one passage, with an evidence sentence."""

    chunk_id: str
    name: str
    kind: str
    evidence: str = ""


@dataclass(frozen=True)
class Passage:
    """One story passage: chunk id, chapter, text (given in story order)."""

    chunk_id: str
    chapter: int
    text: str


@dataclass
class GivenNames:
    """What was decided. `passage_map` maps (chunk id, name, kind) to the
    entity that passage's mention now belongs to, only where that differs from
    the resolution's `mention_map`; `resolution` is the input's with any new
    bare-name entity added (and a bare alias dropped from a person none of its
    mentions went to). `decided` counts mentions by how they were decided
    (BY_PASSAGE, BY_CHAPTER, BY_ANSWER, BY_DEFAULT), `asked` the questions
    put to the store, `defaulted` the groups that took the default,
    `unattached` the mentions attached to no one; `how` each decided mention's
    rule, keyed as `passage_map`."""

    resolution: ResolutionResult
    passage_map: dict[tuple[str, str, str], str] = field(default_factory=dict)
    contexts: dict[str, str] = field(default_factory=dict)
    decided: dict[str, int] = field(default_factory=dict)
    asked: int = 0
    defaulted: int = 0
    unattached: int = 0
    how: dict[tuple[str, str, str], str] = field(default_factory=dict)

    @property
    def attached(self) -> int:
        return sum(self.decided.values())


_PLURAL_POSSESSIVE = re.compile(r"\w['’](?:\s|$)|[(,]")


def _describes(name: str) -> bool:
    """A description rather than a name: the resolver's test, plus a plural
    possessive ("Vole’ father") or a parenthesis or comma ("Vole (the old man)",
    "Mme Vole, née Brun"), which the resolver's does not see."""
    return is_description_shaped(name) or bool(_PLURAL_POSSESSIVE.search(name))


def _identity_words(name: str) -> list[str]:
    """The name's identity tokens in order, titles stripped (`match_name`)."""
    matched = match_name(name)
    keep = name_tokens(matched)
    return [t for t in matched.split() if t in keep]


def given_name(name: str, kind: str) -> str | None:
    """The bare given name `name` is ("M. Ann" -> "ann"), or None: one identity
    word, a person, not a bare title and not a description."""
    if kind != KIND or _describes(name):
        return None
    words = _identity_words(name)
    if len(words) != 1 or len(match_name(name).split()) != 1:
        return None
    return None if is_bare_title(words[0]) else words[0]


def first_name(name: str, kind: str) -> str | None:
    """The first identity word of a person's full name ("Ann Vole" -> "ann"),
    or None for anything that is not a person's name of two words or more, or
    whose first word is not written capitalised ("young Vole")."""
    if kind != KIND or _describes(name):
        return None
    words = _identity_words(name)
    if len(words) < 2:
        return None
    written = next((w for w in re.findall(r"[^\W\d_][\w'’-]*", name)
                    if w.casefold() == words[0]), None)
    return words[0] if written is not None and written[0].isupper() else None


def _role_words(texts: Iterable[str], words: Iterable[str]) -> set[str]:
    """The ones among `words` (casefolded) that the text, capitalised, mostly
    writes after an article: titles and roles."""
    words = set(words)
    if not words:
        return set()
    total: dict[str, int] = {}
    after: dict[str, int] = {}
    pattern = re.compile(r"(?:\b(the|a|an)\s+)?\b([A-ZÀ-Þ][\w’'-]*)", re.IGNORECASE)
    for text in texts:
        for match in pattern.finditer(text):
            word = match.group(2)
            if not word[0].isupper():
                continue
            key = word.casefold()
            if key not in words:
                continue
            total[key] = total.get(key, 0) + 1
            if match.group(1):
                after[key] = after.get(key, 0) + 1
    return {w for w in words if total.get(w) and after.get(w, 0) / total[w] >= ROLE_SHARE}


_SENTENCE = re.compile(r"[^.!?]*(?:[.!?]+[”’\"')\]]*\s*|$)")


def excerpt(text: str, name: str, fallback: str = "") -> str:
    """The sentence of `text` naming `name`, with one either side, at most
    EXCERPT_CHARS; `fallback` (the evidence sentence) when the text does not
    name it."""
    sentences = [s for s in _SENTENCE.findall(text or "") if s.strip()]
    said = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
    at = next((i for i, s in enumerate(sentences) if said.search(s)), None)
    if at is None:
        return " ".join((fallback or "").split())[:EXCERPT_CHARS]
    picked = " ".join(" ".join(s.split()) for s in sentences[max(0, at - 1):at + 2])
    if len(picked) > EXCERPT_CHARS:
        picked = " ".join(sentences[at].split())[:EXCERPT_CHARS]
    return picked


def resolve_given_names(
    book_id: str,
    occurrences: Iterable[Occurrence],
    resolution: ResolutionResult,
    passages: Sequence[Passage],
    *,
    record: Callable[[Question], None] | None = None,
    decide: Callable[[Question], str | None] | None = None,
    refused: Callable[[Question], bool] | None = None,
    question_budget: int | None = None,
) -> GivenNames:
    """Decide each passage's mention of a bare given name (module docstring).

    `occurrences`: every (passage, name, kind) the book's rows name, with an
    evidence sentence; `resolution`: the book's resolution so far; `passages`:
    the story's passages in story order. `record` and `decide` are the
    disambiguation store's (`record`, `answer_for`); `refused(question)` is true
    for a cached "none". With no store rule 3 asks nothing and its mentions
    take the default. `question_budget` caps the questions (None: no cap)."""
    order = {p.chunk_id: i for i, p in enumerate(passages)}
    chapter = {p.chunk_id: p.chapter for p in passages}
    text = {p.chunk_id: p.text for p in passages}
    occurrences = sorted({o for o in occurrences if o.chunk_id in order},
                         key=lambda o: (order[o.chunk_id], o.name, o.kind, o.evidence))

    def target(name: str, kind: str) -> str | None:
        return resolution.mention_map.get((name, kind, book_id))

    forms: dict[str, set[str]] = {}
    for (name, kind, book), eid in resolution.mention_map.items():
        if book == book_id:
            forms.setdefault(eid, set()).add(name)
    entities = {e.id: e for e in resolution.entities}
    for eid, entity in entities.items():
        forms.setdefault(eid, set()).add(entity.name)

    # People by the first word of their full names, with their titles.
    by_first: dict[str, set[str]] = {}
    full_forms: dict[str, set[str]] = {}
    titles: dict[str, set[str]] = {}
    for eid, names in forms.items():
        entity = entities.get(eid)
        if entity is None or entity.kind != KIND:
            continue
        for name in names:
            titles.setdefault(eid, set()).update(leading_titles(name))
            first = first_name(name, KIND)
            if first is not None:
                by_first.setdefault(first, set()).add(eid)
                full_forms.setdefault(eid, set()).add(name)

    # A word that closes at least as many people's full names as it opens (not
    # counting titled forms) is a surname.
    opens: dict[str, set[str]] = {}
    closes: dict[str, set[str]] = {}
    for eid, names in forms.items():
        entity = entities.get(eid)
        if entity is None or entity.kind != KIND:
            continue
        for name in names:
            if _describes(name):
                continue
            ws = _identity_words(name)
            if len(ws) >= 2:
                if not leading_titles(name):  # "Baroness Vole" does not open with Vole
                    opens.setdefault(ws[0], set()).add(eid)
                closes.setdefault(ws[-1], set()).add(eid)
    surnames = {w for w, e in closes.items() if len(e) >= len(opens.get(w, ()))}

    bare = {o.name: given_name(o.name, KIND) for o in occurrences if o.kind == KIND}
    words = {w for w in bare.values() if w is not None and w in by_first and w not in surnames}
    roles = _role_words(text.values(), words)

    among_of: dict[str, list[str]] = {}

    def candidates(name: str) -> list[str]:
        if name not in among_of:
            word = bare.get(name)
            mine = leading_titles(name)
            among_of[name] = [] if word is None or word not in by_first or word in roles or word in surnames \
                else sorted(eid for eid in by_first[word]
                            if not titles_conflict(mine, titles.get(eid, ())))
        return among_of[name]

    pending = [o for o in occurrences if o.kind == KIND and candidates(o.name)]
    out = GivenNames(resolution=resolution)
    if not pending:
        return out

    # Where each candidate is named by a name other than a bare given name:
    # its extracted mentions, and the passages whose text names it in full.
    wanted = {eid for o in pending for eid in candidates(o.name)}
    anchors: dict[str, set[str]] = {eid: set() for eid in wanted}
    for o in occurrences:
        eid = target(o.name, o.kind)
        if eid in anchors and given_name(o.name, o.kind) is None:
            anchors[eid].add(o.chunk_id)
    for eid in wanted:
        said = [re.compile(rf"(?<!\w){re.escape(f)}(?!\w)", re.IGNORECASE)
                for f in sorted(full_forms.get(eid, ())) if f.strip()]
        for p in passages:
            if p.chunk_id not in anchors[eid] and any(s.search(p.text) for s in said):
                anchors[eid].add(p.chunk_id)
    in_chapter: dict[str, dict[int, list[int]]] = {}
    for eid, chunks in anchors.items():
        by_chapter: dict[int, list[int]] = {}
        for c in chunks:
            by_chapter.setdefault(chapter[c], []).append(order[c])
        in_chapter[eid] = by_chapter

    def by_rule(o: Occurrence, among: list[str]) -> tuple[str | None, str | None]:
        """(entity, rule) by rules 1-2; (None, None) when they cannot tell."""
        ch, at = chapter[o.chunk_id], order[o.chunk_id]
        near = {}
        for eid in among:
            gaps = [abs(i - at) for i in in_chapter[eid].get(ch, ()) if abs(i - at) <= NEAR]
            if gaps:
                near[eid] = min(gaps)
        if near:
            best = min(near.values())
            closest = [eid for eid, gap in near.items() if gap == best]
            return (closest[0], BY_PASSAGE) if len(closest) == 1 else (None, None)
        named = [eid for eid in among if ch in in_chapter[eid]]
        return (named[0], BY_CHAPTER) if len(named) == 1 else (None, None)

    def default_for(name: str, kind: str, among: list[str]) -> str:
        """The candidate the book most strongly ties `name` to."""
        base = target(name, kind)
        if base in among:
            return base
        return max(among, key=lambda eid: (len(anchors[eid]), tuple(-ord(c) for c in eid)))

    decided: dict[tuple[str, str, str], str | None] = {}
    groups: dict[tuple[str, int], list[Occurrence]] = {}
    for o in pending:
        key = (o.chunk_id, o.name, o.kind)
        if key in decided:
            continue
        chosen, rule = by_rule(o, candidates(o.name))
        decided[key] = chosen
        if chosen is not None:
            out.decided[rule] = out.decided.get(rule, 0) + 1
            out.how[key] = rule
        else:
            groups.setdefault((o.name, chapter[o.chunk_id]), []).append(o)

    # Rule 3: one question per (name, chapter), largest groups first.
    ranked = sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0][1], kv[0][0]))
    asked: set[str] = set()
    refusals = 0
    for rank, ((name, _), items) in enumerate(ranked):
        among = candidates(name)
        chosen, rule, none = None, BY_DEFAULT, False
        if (record is not None or decide is not None) and (
                question_budget is None or rank < question_budget):
            picks = [items[i] for i in sorted({0, len(items) // 2, len(items) - 1})]
            shown = [excerpt(text[o.chunk_id], name, o.evidence)[:PASSAGE_CHARS]
                     for o in picks[:QUESTION_PASSAGES]]
            question = Question(
                mention=name, kind=KIND, book_id=book_id,
                evidence=" || ".join(dict.fromkeys(x for x in shown if x)),
                candidates=tuple(Candidate(id=eid, name=entities[eid].name)
                                 for eid in among))
            if record is not None:
                record(question)
            asked.add(question.key)
            answer = decide(question) if decide is not None else None
            if answer in among:
                chosen, rule = answer, BY_ANSWER
            elif refused is not None and refused(question):
                none = True
                refusals += 1
        if chosen is None and not none:
            chosen = default_for(name, KIND, among)
            out.defaulted += 1
        for o in items:
            key = (o.chunk_id, o.name, o.kind)
            decided[key] = chosen
            if chosen is not None:
                out.decided[rule] = out.decided.get(rule, 0) + 1
                out.how[key] = rule
            else:
                out.unattached += 1
    out.asked = len(asked)
    if ranked:
        logger.info("given names: %d groups, %d asked, %d defaulted, %d refused",
                    len(ranked), len(asked), out.defaulted, refusals)

    # Where the mentions attached to no one go: the bare name's own entity, or
    # a new one when the resolver gave the name to a candidate.
    attached_to: dict[str, set[str]] = {}
    loose: dict[tuple[str, str], list[Occurrence]] = {}
    evidence = {(o.chunk_id, o.name, o.kind): o for o in pending}
    for (chunk_id, name, kind), chosen in decided.items():
        base = target(name, kind)
        if chosen is not None:
            attached_to.setdefault(name, set()).add(chosen)
            if chosen != base:
                out.passage_map[(chunk_id, name, kind)] = chosen
        elif base in candidates(name):
            loose.setdefault((bare[name], kind), []).append(evidence[(chunk_id, name, kind)])

    if not loose:
        return out
    # A bare spelling none of whose mentions went to the person the resolver
    # gave it to no longer names that person.
    dropped: dict[str, set[str]] = {}
    for (word, kind), items in loose.items():
        for name in {o.name for o in items}:
            base = target(name, kind)
            if base is not None and base not in attached_to.get(name, set()):
                dropped.setdefault(base, set()).add(normalize_name(name))
    new_entities = []
    for entity in resolution.entities:
        gone = dropped.get(entity.id, set())
        if gone:
            keep = [a for a in entity.aliases if a not in gone]
            entity = replace(entity, aliases=tuple(keep))
        new_entities.append(entity)
    aliases = [a for a in resolution.aliases
               if normalize_name(a.alias_name) not in dropped.get(a.canonical_id, set())]
    taken = {e.id for e in new_entities} | {a.alias_id for a in aliases}
    for (word, kind), items in sorted(loose.items()):
        new_id = disambiguated_entity_id(word, kind, taken)
        taken.add(new_id)
        names = sorted({o.name for o in items})
        new_entities.append(CanonicalEntity(
            id=new_id, name=display_name(names), kind=kind,
            aliases=tuple(sorted({normalize_name(n) for n in names})),
            book_ids=(book_id,)))
        out.contexts[new_id] = min(o.evidence for o in items)
        for o in items:
            out.passage_map[(o.chunk_id, o.name, o.kind)] = new_id
    out.resolution = ResolutionResult(entities=new_entities, aliases=aliases,
                                      mention_map=dict(resolution.mention_map))
    return out


def occurrences_from(rows: Iterable[Mapping], named_kinds: Callable[[Mapping], list]) -> list[Occurrence]:
    """Every (passage, name, kind) the rows name, each with its row's evidence
    (the smallest, so the result is a function of the rows, not their order)."""
    found: dict[tuple[str, str, str], str] = {}
    for row in rows:
        chunk_id = str(row.get("chunk_id") or "")
        sentence = str(row.get("evidence") or "")
        for name, kind in named_kinds(row):
            key = (chunk_id, name, kind)
            if key not in found or sentence < found[key]:
                found[key] = sentence
    return [Occurrence(c, n, k, e) for (c, n, k), e in found.items()]
