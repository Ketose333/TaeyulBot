"""Suno 10계열 Canonical Baseline 69어절 가드레일·편곡 길이·생성 명령 테스트."""
from __future__ import annotations

import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.commands.suno import SunoGroup
from app.utils.suno_engine import (
    apply_bpm_override,
    compute_arrangement,
    get_baseline,
    load_baselines,
    load_guardrails,
    parse_suno_llm_response,
    validate_rhythm_game_styles,
)


def test_all_10_migrated_baselines_pass_69_word_guardrails():
    baselines = load_baselines()
    guardrails = load_guardrails()
    assert len(baselines) == guardrails["expected_prompt_count"] == 10

    for item in baselines:
        issues = validate_rhythm_game_styles(item["styles"], family=item["family"])
        assert issues == [], f"{item['family']} 위반: {issues}"

    original = get_baseline("original")
    assert original is not None
    digest = hashlib.sha256(original["styles"].encode("utf-8")).hexdigest()
    assert digest == guardrails["original_styles_sha256"]


def test_validate_rhythm_game_styles_catches_violations():
    original = get_baseline("original")["styles"]

    # 1) 어절 수 불일치
    assert any("어절 수" in msg for msg in validate_rhythm_game_styles("short prompt"))

    # 2) 불변 어절 변경
    broken_word = original.replace("high-energy", "low-energy", 1)
    assert any("1번 불변 어절" in msg for msg in validate_rhythm_game_styles(broken_word))

    # 3) 장르 고정 어절 변경 (original은 4번 electronic)
    wrong_family = validate_rhythm_game_styles(original, family="chiptune")
    assert any("chiptune 고정 어절" in msg for msg in wrong_family)


def test_apply_bpm_override_replaces_only_7th_word():
    original = get_baseline("original")["styles"]
    updated = apply_bpm_override(original, 174)
    assert updated.split()[6] == "174"
    assert len(updated.split()) == 69
    assert apply_bpm_override(original, None) == original


def test_compute_arrangement_matches_174_bpm_96_bars_reference():
    arr = compute_arrangement(174, bars=96, beats_per_bar=4)
    assert arr["duration_text"] == "2:12.41"
    assert round(arr["eight_bar_seconds"], 2) == 11.03
    assert arr["sections"][0] == ("Intro", 1, 8)
    assert arr["sections"][-1] == ("Outro", 89, 96)


def test_parse_suno_llm_response_handles_json_fences_and_inst_mode():
    raw = '```json\n{"styles": "upbeat chiptune, 150 BPM", "exclude": "vocals", "lyrics": "should drop"}\n```'
    inst = parse_suno_llm_response(raw, vocal=False)
    assert inst["styles"] == "upbeat chiptune, 150 BPM"
    assert inst["exclude"] == "vocals"
    assert inst["lyrics"] == ""

    voc = parse_suno_llm_response(raw, vocal=True)
    assert voc["lyrics"] == "should drop"


@pytest.mark.asyncio
async def test_suno_preset_and_length_and_validate_commands():
    group = SunoGroup()

    interaction = SimpleNamespace(
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await group.preset.callback(group, interaction, "dnb-rhythm-game", None)
    sent = interaction.response.send_message.await_args.args[0]
    assert "DnB (174)" in sent
    assert "2:12.41" in sent
    assert "rhythm game dnb music at 174 BPM" in sent

    interaction2 = SimpleNamespace(
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await group.arrangement_length.callback(group, interaction2, 174, 96, 4)
    sent2 = interaction2.response.send_message.await_args.args[0]
    assert "2:12.41" in sent2
    assert "Final Drop" in sent2

    interaction3 = SimpleNamespace(
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await group.validate.callback(group, interaction3, get_baseline("artcore")["styles"], "artcore")
    assert "통과" in interaction3.response.send_message.await_args.args[0]


@pytest.mark.asyncio
async def test_suno_generate_command_uses_llm_oneshot():
    group = SunoGroup()
    llm_service = SimpleNamespace(
        complete_oneshot=AsyncMock(
            return_value='{"styles": "melancholic piano ballad, 78 BPM", "exclude": "heavy metal", "lyrics": "[Verse 1]\\n밤하늘 아래"}'
        )
    )
    interaction = SimpleNamespace(
        channel=SimpleNamespace(id=100),
        user=SimpleNamespace(id=1),
        client=SimpleNamespace(llm_service=llm_service),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )

    await group.generate.callback(group, interaction, "비 오는 밤 피아노 발라드", True, 78, "")

    llm_service.complete_oneshot.assert_awaited_once()
    sent = interaction.followup.send.await_args.args[0]
    assert "melancholic piano ballad" in sent
    assert "heavy metal" in sent
    assert "[Verse 1]" in sent
