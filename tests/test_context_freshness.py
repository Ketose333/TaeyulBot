"""대화 맥락 신선도(장시간 공백 차단) 및 슬래시 커맨드 출력 히스토리 동기화 테스트."""
from __future__ import annotations

import time
from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.services.llm_service import (
    CHAT_STALE_SECONDS,
    LLMService,
    _deserialize_message,
    _select_context_messages,
    _serialize_message,
)


def test_serialize_and_deserialize_preserve_timestamp_and_legacy_entries():
    msg = HumanMessage(content="안녕", additional_kwargs={"ts": 1700000000.5})
    raw = _serialize_message(msg)
    assert raw == {"role": "user", "content": "안녕", "ts": 1700000000.5}

    restored = _deserialize_message(raw)
    assert restored.content == "안녕"
    assert restored.additional_kwargs["ts"] == 1700000000.5

    # ts가 없는 기존 히스토리 항목도 정상 복원되어야 한다.
    legacy = _deserialize_message({"role": "ai", "content": "옛날 응답"})
    assert isinstance(legacy, AIMessage)
    assert legacy.content == "옛날 응답"
    assert "ts" not in legacy.additional_kwargs


def test_select_context_messages_drops_stale_turns_in_normal_chat():
    now = 1_700_050_000.0
    old_ts = now - (CHAT_STALE_SECONDS + 600)
    recent_ts = now - 60

    history = [
        HumanMessage(content="랜딩페이지 작업해줘", additional_kwargs={"ts": old_ts}),
        AIMessage(content="랜딩페이지 정리해줄게", additional_kwargs={"ts": old_ts + 5}),
        HumanMessage(content="[/수노 생성] 디지고어", additional_kwargs={"ts": recent_ts}),
        AIMessage(content="🎵 Suno 결과...", additional_kwargs={"ts": recent_ts + 2}),
        HumanMessage(content="너무 짧은 것 같아", additional_kwargs={"ts": now}),
    ]

    selected = _select_context_messages(history, 12, rp_active=False, now=now)
    contents = [m.content for m in selected]
    assert "랜딩페이지 작업해줘" not in contents
    assert "🎵 Suno 결과..." in contents
    assert contents[-1] == "너무 짧은 것 같아"


def test_select_context_messages_keeps_long_gap_turns_in_rp_mode():
    now = 1_700_050_000.0
    old_ts = now - (CHAT_STALE_SECONDS * 3)
    history = [
        HumanMessage(content="연구소 문이 열렸다", additional_kwargs={"ts": old_ts}),
        AIMessage(content="조심해서 들어가자", additional_kwargs={"ts": old_ts + 10}),
        HumanMessage(content="안쪽을 살핀다", additional_kwargs={"ts": now}),
    ]

    selected = _select_context_messages(history, 20, rp_active=True, now=now)
    assert len(selected) == 3


@pytest.mark.asyncio
async def test_record_command_turn_persists_with_timestamp(tmp_path):
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.history_file_path = str(tmp_path / "chat_history.json")
        svc.locks = {}

        before = time.time() - 1
        await svc.record_command_turn("dm-1", "[/수노 생성] 디지고어", "🎵 **Suno (보컬)**\n...")

        loaded = svc._load_history_unsafe("dm-1")
        assert len(loaded) == 2
        assert loaded[0].content == "[/수노 생성] 디지고어"
        assert "Suno (보컬)" in loaded[1].content
        assert loaded[0].additional_kwargs["ts"] >= before
        assert loaded[1].additional_kwargs["ts"] >= before
