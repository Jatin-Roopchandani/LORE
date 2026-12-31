"""The Turkish answer-language rule is present in chat and book-processing prompts."""
from __future__ import annotations

from lore.beats import build as beats_build
from lore.codex import build as codex_build
from lore.codex import intro as codex_intro
from lore.extract import prompts as extract_prompts
from lore.query import decompose, deep, identity, storymap, synthesize, write


def test_processing_prompts_carry_the_turkish_language_rule() -> None:
    prompts = {
        "extract": extract_prompts.build_prompt("Bir pasaj."),
        "beats": beats_build.BEATS_PROMPT,
        "codex": codex_build.CODEX_PROMPT,
        "intro": codex_intro.INTRO_PROMPT,
    }
    for name, prompt in prompts.items():
        assert "Türkçe" in prompt, name
        if name != "intro":
            assert "JSON keys" in prompt, name


def test_chat_prompts_carry_the_turkish_language_rule() -> None:
    prompts = {
        "claims": synthesize._PROMPT,
        "writer": write.WRITER_PROMPT,
        "story_writer": write.STORY_WRITER_PROMPT,
        "writer_intro": write.INTRO_PROMPT,
        "planner": deep.PLANNER_PROMPT,
        "storymap": storymap.SELECTION_PROMPT,
        "storymap_restate": storymap.RESTATE_PROMPT,
        "threads": identity.THREADS_PROMPT,
        "decompose": decompose._PROMPT,
    }
    for name, prompt in prompts.items():
        assert "Türkçe" in prompt, name
        assert "JSON keys" in prompt or "JSON" in prompt, name


def test_code_said_turkish_strings_are_turkish() -> None:
    assert "cevap" in synthesize.REFUSAL.lower()
    assert "pasaj" in write.UNANSWERED_LEAD.lower()
    assert "Kısa cevap" == write.SHORT_ANSWER_HEADING
    assert "İçindekiler" == write.CONTENTS_HEADING
    assert "bilgi" in synthesize.REFUSAL.lower()
    from lore.query import interpret, recap
    assert "kanıt" in interpret.NO_VERDICT_LINE.lower()
    assert "hikâye" in recap.NOTHING_VISIBLE.lower()
