"""The codex's identity line rests on lore/query/identity.py: the names the
text links to the entity and its closest ties join the pack and the prompt,
and a true identity, with its chain, leads the profile once every link of it
has been read.

Invented throughout: Mira Cole's household (tests/test_query_threads.py), and
Tom Reed, who is really the lost Wat Vole.
"""
from __future__ import annotations

from lore.codex import build
from lore.codex.build import CodexAnswer, CodexEntity, Evidence, IdentityItem, StatementItem
from lore.mcp.stores import open_stores
from lore.query.identity import Ground, profile_ground
from lore.query.models import Passage
from tests.test_query_threads import config, storymap_config  # noqa: F401

P = [
    "Tom Reed came to the mill as a boy and took the miller's trade.",
    "The miller found a baby in a basket by the weir and called him Tom.",
    "Old Ann Vole wept for her son Wat, lost at the weir years ago.",
    "The basket by the weir bore the Vole mark, so Tom Reed is Wat Vole.",
]


def _evidence(**kw) -> Evidence:
    passages = tuple(Passage(n=i + 1, chunk_id=f"bk:{i + 1}:0", book_id="bk",
                             chapter_seq=i + 1, text=t) for i, t in enumerate(P))
    return Evidence(beats=(), passages=passages, labels=tuple(f"ch {i + 1}" for i in range(4)),
                    cap=8, **kw)


ENTITY = CodexEntity(id="e_tom", name="Tom Reed", kind="Character")


def _entry(identity, statements=()):
    raw = CodexAnswer(summary="s", identity=identity, statements=list(statements))
    return build.verify_entry(raw, ENTITY, 1, _evidence(), "h")


def test_a_true_identity_leads_and_is_pinned_to_its_latest_link() -> None:
    entry = _entry([
        IdentityItem(text="Tom Reed is the miller's apprentice.",
                     quote="took the miller's trade"),
        IdentityItem(text="Tom Reed is really Wat Vole, the baby the miller found at the weir.",
                     quote="so Tom Reed is Wat Vole", true_identity=True,
                     links=["found a baby in a basket by the weir",
                            "her son Wat, lost at the weir"]),
    ])
    first, second = entry.statements[:2]
    assert first.text.startswith("Tom Reed is really Wat Vole")
    assert first.chunk_id == "bk:4:0"  # where the last link is read
    assert second.chunk_id == "bk:1:0"


def test_a_chain_with_a_link_the_passages_do_not_hold_is_dropped() -> None:
    entry = _entry([
        IdentityItem(text="Tom Reed is the miller's apprentice.",
                     quote="took the miller's trade"),
        IdentityItem(text="Tom Reed is really Wat Vole.", quote="so Tom Reed is Wat Vole",
                     true_identity=True, links=["the miller confessed it on his deathbed"]),
    ])
    assert [s.chunk_id for s in entry.statements if s.aspect == "identity"] == ["bk:1:0"]


def test_links_count_only_on_a_true_identity() -> None:
    # An ordinary identity line is pinned by its own quote, as before.
    entry = _entry([IdentityItem(text="Tom Reed is the miller's apprentice.",
                                 quote="took the miller's trade",
                                 links=["so Tom Reed is Wat Vole"])],
                   [StatementItem(aspect="role", text="He works the mill.",
                                  quote="took the miller's trade")])
    assert entry.statements[0].chunk_id == "bk:1:0"


def test_the_prompt_lists_the_linked_names_and_ties() -> None:
    evidence = _evidence(names=(("Tom Reed", None), ("Wat Vole", 4)),
                         ties=((("Ann Vole",), (3,)),))
    prompt = build.render_prompt(ENTITY, evidence)
    assert "- Wat Vole [4]" in prompt
    assert "- Ann Vole [3]" in prompt
    assert "true_identity" in prompt
    # Without either, the prompt has no such lines.
    plain = build.render_prompt(ENTITY, _evidence())
    assert "Names the text gives it" not in plain and "closest ties" not in plain
    assert build.evidence_hash(ENTITY, evidence) != build.evidence_hash(ENTITY, _evidence())


def test_the_ground_comes_from_identity(config) -> None:  # noqa: F811
    with open_stores(config) as s:
        ground = profile_ground(s.conn, s.kuzu, "h_mira", None, seed=["Mira Cole"])
    assert isinstance(ground, Ground)
    assert ground.names and ground.names[0] == ("Mira Cole", "")
    for _tied, _names, passages in ground.ties:
        assert passages
