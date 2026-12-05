"""토큰 다이어트(조건부 도구 바인딩·컨텍스트 축소), 다단계/OpenAI 호환 폴백, 타임아웃 분리, /dm정리·/상태 테스트."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from app.commands.bot_settings import BotSettingsCog
from app.config import CHAT_CONTEXT_WINDOW, LLM_AGENT_TIMEOUT_SECONDS, LLM_TIMEOUT_SECONDS
from app.services.llm_service import LLMService
from app.utils.openai_compat_llm import OpenAICompatChatClient


@pytest.mark.asyncio
async def test_owner_casual_chat_skips_agent_tools_and_uses_normal_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr("app.utils.memory_tool.MEMORY_PATH", str(tmp_path / "MEMORY.md"))
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.history_file_path = str(tmp_path / "chat_history.json")
        svc.locks = {}
        svc.gemini_api_key = ""
        svc.groq_api_key = ""
        svc.owner_discord_id = "42"
        svc.owner_context_prompt = ""
        svc.groq_llm = None
        svc.gemini_llm = MagicMock()

        bound_names = []
        captured_timeouts = []
        orig_build = svc._build_engine_chain

        def spy_build(preferred, temp, timeout):
            captured_timeouts.append(timeout)
            return orig_build(preferred, temp, timeout)

        svc._build_engine_chain = spy_build

        def bind_tools(tools):
            bound_names.extend(t.name for t in tools)
            return svc.gemini_llm

        async def ainvoke(*args, **kwargs):
            return SimpleNamespace(content="안녕!", tool_calls=None)

        svc.gemini_llm.bind_tools = bind_tools
        svc.gemini_llm.ainvoke = ainvoke

        reply, _ = await svc.generate_response("123", "오늘 저녁 뭐 먹지", author_id="42", is_direct_address=True)

    assert reply == "안녕!"
    assert captured_timeouts == [LLM_TIMEOUT_SECONDS]
    assert not ({"remember", "schedule_reminder", "read_file", "load_skill"} & set(bound_names))


@pytest.mark.asyncio
async def test_owner_agent_request_uses_agent_timeout_and_limits_context_window(tmp_path, monkeypatch):
    monkeypatch.setattr("app.utils.memory_tool.MEMORY_PATH", str(tmp_path / "MEMORY.md"))
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.history_file_path = str(tmp_path / "chat_history.json")
        svc.locks = {}
        svc.gemini_api_key = ""
        svc.groq_api_key = ""
        svc.owner_discord_id = "42"
        svc.owner_context_prompt = ""
        svc.groq_llm = None
        svc.gemini_llm = MagicMock()

        # 25개 이전 메시지를 미리 저장해 컨텍스트가 CHAT_CONTEXT_WINDOW로 잘리는지 확인
        svc._save_history_unsafe("123", [HumanMessage(content=f"msg-{i}") for i in range(25)])

        captured_timeouts = []
        captured_msg_count = []
        orig_build = svc._build_engine_chain

        def spy_build(preferred, temp, timeout):
            captured_timeouts.append(timeout)
            return orig_build(preferred, temp, timeout)

        svc._build_engine_chain = spy_build

        async def ainvoke(messages, *args, **kwargs):
            captured_msg_count.append(len(messages))
            return SimpleNamespace(content="확인했어", tool_calls=None)

        svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm
        svc.gemini_llm.ainvoke = ainvoke

        await svc.generate_response("123", "작업 파일 확인해줘", author_id="42", is_direct_address=True)

    assert captured_timeouts == [LLM_AGENT_TIMEOUT_SECONDS]
    # SystemMessage 1개 + CHAT_CONTEXT_WINDOW
    assert captured_msg_count == [1 + CHAT_CONTEXT_WINDOW]


def test_build_engine_chain_includes_lite_and_openai_compat_fallbacks(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-dummy-test-key-00000000")
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_MODELS_TOKEN", raising=False)

    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.gemini_api_key = "dummy-gemini"
        svc.groq_api_key = "dummy-groq"
        svc._get_llm_engine = lambda name, temp, model=None, timeout=30: f"eng({name}:{model or 'default'}:{timeout})"

        chain = svc._build_engine_chain("gemini:gemini-3.8-flash", 0.7, timeout=55)

    names = [name for name, _ in chain]
    assert names[0] == "gemini:gemini-3.8-flash"
    assert names[1] == "gemini:gemini-3.1-flash-lite"
    assert names[2] == "groq:openai/gpt-oss-120b"
    assert names[3].startswith("cerebras:")
    assert isinstance(chain[3][1], OpenAICompatChatClient)


@pytest.mark.asyncio
async def test_circuit_breaker_skips_cooled_down_model_and_falls_open_if_all_cooled():
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.cooldown_until = {}
        svc._mark_cooldown("gemini:gemini-3.8-flash", seconds=120)

        engines = [
            ("gemini:gemini-3.8-flash", "eng1"),
            ("gemini:gemini-3.1-flash-lite", "eng2"),
        ]
        filtered = svc._apply_cooldown_filter(engines)
        assert [name for name, _ in filtered] == ["gemini:gemini-3.1-flash-lite"]

        # 모든 엔진이 쿨다운 중이면 전체를 시도(fail-open)
        svc._mark_cooldown("gemini:gemini-3.1-flash-lite", seconds=120)
        filtered_all = svc._apply_cooldown_filter(engines)
        assert [name for name, _ in filtered_all] == ["gemini:gemini-3.8-flash", "gemini:gemini-3.1-flash-lite"]


@pytest.mark.asyncio
async def test_rp_judge_uses_lightweight_model_with_short_timeout():
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.cooldown_until = {}
        captured = []

        class FakeJudge:
            async def ainvoke(self, messages):
                return SimpleNamespace(content="SKIP")

        def fake_get_engine(prov, temp, model=None, timeout=30):
            captured.append((prov, model, timeout))
            return FakeJudge()

        svc._get_llm_engine = fake_get_engine
        skip = await svc._rp_should_skip_reply([], "철수", "영희야 밥 먹자")

    assert skip is True
    assert captured[0] == ("gemini", "gemini-3.5-flash-lite", 6)


@pytest.mark.asyncio
async def test_openai_compat_client_parses_content_and_tool_calls():
    @tool
    def ping(msg: str) -> str:
        """ping tool."""
        return msg

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "choices": [{
            "message": {
                "content": "",
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "ping", "arguments": '{"msg": "hi"}'},
                }],
            }
        }]
    }

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=fake_resp)
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_http

    client = OpenAICompatChatClient(
        provider="cerebras",
        model="llama-3.3-70b",
        api_key="csk-dummy-0000",
        base_url="https://api.cerebras.ai/v1",
    ).bind_tools([ping])

    with patch("app.utils.openai_compat_llm.httpx.AsyncClient", return_value=mock_cm):
        ai_msg = await client.ainvoke([HumanMessage(content="test")])

    assert ai_msg.tool_calls == [{"id": "call_1", "name": "ping", "args": {"msg": "hi"}, "type": "tool_call"}]


@pytest.mark.asyncio
async def test_openai_compat_client_redacts_echoed_key_and_handles_null_tool_args():
    secret = "csk-echoed-secret-key-9999999999"
    fake_err = MagicMock()
    fake_err.status_code = 401
    fake_err.json.return_value = {"error": {"message": f"Incorrect API key provided: {secret}"}}
    fake_err.text = f"Incorrect API key provided: {secret}"

    mock_http = AsyncMock()
    mock_http.post = AsyncMock(return_value=fake_err)
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_http

    client = OpenAICompatChatClient(
        provider="cerebras",
        model="llama-3.3-70b",
        api_key=secret,
        base_url="https://api.cerebras.ai/v1",
    )

    with patch("app.utils.openai_compat_llm.httpx.AsyncClient", return_value=mock_cm):
        with pytest.raises(RuntimeError) as exc_info:
            await client.ainvoke([HumanMessage(content="test")])

    assert secret not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)

    # non-dict arguments ("null", "[]") safely normalize to {}
    fake_ok = MagicMock()
    fake_ok.status_code = 200
    fake_ok.json.return_value = {
        "choices": [{
            "message": {
                "content": "",
                "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": "list_reminders", "arguments": "null"}},
                    {"id": "c2", "type": "function", "function": {"name": "list_reminders", "arguments": "[]"}},
                ],
            }
        }]
    }
    mock_http.post = AsyncMock(return_value=fake_ok)
    with patch("app.utils.openai_compat_llm.httpx.AsyncClient", return_value=mock_cm):
        ai_msg = await client.ainvoke([HumanMessage(content="test")])
    assert [tc["args"] for tc in ai_msg.tool_calls] == [{}, {}]


@pytest.mark.asyncio
async def test_clean_bot_messages_fails_closed_when_bot_id_missing():
    cog = BotSettingsCog(MagicMock())
    interaction = SimpleNamespace(
        guild=None,
        channel=SimpleNamespace(id=555, history=AsyncMock()),
        user=SimpleNamespace(id=111),
        client=SimpleNamespace(user=None),
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await cog.clean_bot_messages.callback(cog, interaction, 개수=5, 기억초기화=False)
    assert "봇 정보를 확인할 수 없습니다" in interaction.response.send_message.await_args.args[0]


@pytest.mark.asyncio
async def test_clean_bot_messages_deletes_only_bot_messages_and_resets_history():
    cog = BotSettingsCog(MagicMock())

    bot_msg_1 = SimpleNamespace(author=SimpleNamespace(id=999), delete=AsyncMock())
    user_msg = SimpleNamespace(author=SimpleNamespace(id=111), delete=AsyncMock())
    bot_msg_2 = SimpleNamespace(author=SimpleNamespace(id=999), delete=AsyncMock())

    async def fake_history(limit=60):
        for m in (bot_msg_1, user_msg, bot_msg_2):
            yield m

    channel = SimpleNamespace(id=555, history=fake_history)
    reset_history = AsyncMock()
    interaction = SimpleNamespace(
        guild=None,
        channel=channel,
        user=SimpleNamespace(id=111),
        client=SimpleNamespace(
            user=SimpleNamespace(id=999),
            llm_service=SimpleNamespace(reset_history=reset_history),
        ),
        response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )

    await cog.clean_bot_messages.callback(cog, interaction, 개수=10, 기억초기화=True)

    bot_msg_1.delete.assert_awaited_once()
    bot_msg_2.delete.assert_awaited_once()
    user_msg.delete.assert_not_awaited()
    reset_history.assert_awaited_once_with("555")
    sent = interaction.followup.send.await_args.args[0]
    assert "2개" in sent
    assert "초기화" in sent


@pytest.mark.asyncio
async def test_clean_bot_messages_in_guild_requires_manage_messages_or_owner(monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "42")
    cog = BotSettingsCog(MagicMock())

    # 일반 멤버(권한 없음) 차단
    no_perm_channel = SimpleNamespace(
        id=2,
        permissions_for=lambda _u: SimpleNamespace(manage_messages=False),
        history=AsyncMock(),
    )
    guest_interaction = SimpleNamespace(
        guild=SimpleNamespace(id=1),
        channel=no_perm_channel,
        user=SimpleNamespace(id=111),
        client=SimpleNamespace(user=SimpleNamespace(id=999)),
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await cog.clean_bot_messages.callback(cog, guest_interaction, 개수=5, 기억초기화=False)
    assert "메시지 관리 권한" in guest_interaction.response.send_message.await_args.args[0]

    # 권한 있는 관리자는 서버 채널에서도 삭제 가능
    bot_msg = SimpleNamespace(author=SimpleNamespace(id=999), delete=AsyncMock())

    async def fake_history(limit=60):
        yield bot_msg

    mod_channel = SimpleNamespace(
        id=2,
        permissions_for=lambda _u: SimpleNamespace(manage_messages=True),
        history=fake_history,
    )
    mod_interaction = SimpleNamespace(
        guild=SimpleNamespace(id=1),
        channel=mod_channel,
        user=SimpleNamespace(id=222),
        client=SimpleNamespace(user=SimpleNamespace(id=999)),
        response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    await cog.clean_bot_messages.callback(cog, mod_interaction, 개수=5, 기억초기화=False)
    bot_msg.delete.assert_awaited_once()
    assert "1개" in mod_interaction.followup.send.await_args.args[0]


@pytest.mark.asyncio
async def test_bot_status_is_owner_only_and_shows_providers_and_failures(tmp_path, monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "42")
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-dummy-secret-value-123456")
    monkeypatch.setattr("app.utils.channel_settings.SETTINGS_PATH", str(tmp_path / "settings.json"))
    monkeypatch.setattr("app.utils.rp_store.ROOMS_PATH", str(tmp_path / "rooms.json"))
    monkeypatch.setattr("app.utils.reminder_store.REMINDERS_PATH", str(tmp_path / "reminders.json"))

    cog = BotSettingsCog(MagicMock())

    # 비오너 차단
    guest_interaction = SimpleNamespace(
        channel=SimpleNamespace(id=100),
        user=SimpleNamespace(id=7),
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await cog.show_status.callback(cog, guest_interaction)
    assert "오너만" in guest_interaction.response.send_message.await_args.args[0]

    # 오너 정상 조회 (시크릿 값은 절대 미포함)
    owner_interaction = SimpleNamespace(
        channel=SimpleNamespace(id=100),
        user=SimpleNamespace(id=42),
        client=SimpleNamespace(
            llm_service=SimpleNamespace(
                gemini_api_key="dummy-gem",
                groq_api_key="dummy-groq",
                recent_failures=[("12-06 00:50", "gemini:gemini-3.8-flash", "504 Timeout")],
            ),
            runner_hub=SimpleNamespace(connected=True, commands={"a": {}, "b": {}}),
        ),
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await cog.show_status.callback(cog, owner_interaction)
    sent = owner_interaction.response.send_message.await_args.args[0]
    assert "Gemini ON" in sent
    assert "Cerebras ON" in sent
    assert "연결됨 (명령 2개)" in sent
    assert "504 Timeout" in sent
    assert "csk-dummy-secret-value" not in sent
