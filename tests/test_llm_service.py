import os
import tempfile
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.llm_service import LLMService, _serialize_message, _deserialize_message, _strip_leaked_speaker_labels
from langchain_core.messages import HumanMessage, AIMessage

def test_strip_leaked_speaker_labels_leading():
    text = "김은성: 발표 잘 될 거야! 긴장하지 마."
    assert _strip_leaked_speaker_labels(text, ["김은성", "한태율"]) == "발표 잘 될 거야! 긴장하지 마."

def test_strip_leaked_speaker_labels_hallucinated_turn():
    text = "그래, 잘 될 거야!\n김은성: 고마워\n한태율: 힘내"
    assert _strip_leaked_speaker_labels(text, ["김은성", "한태율"]) == "그래, 잘 될 거야!"

def test_strip_leaked_speaker_labels_no_match_untouched():
    text = "결론: 오늘 운세는 좋아."
    assert _strip_leaked_speaker_labels(text, ["김은성", "한태율"]) == text

def test_serialization():
    msg = HumanMessage(content="hello")
    serialized = _serialize_message(msg)
    assert serialized == {"role": "user", "content": "hello"}
    
    deserialized = _deserialize_message(serialized)
    assert isinstance(deserialized, HumanMessage)
    assert deserialized.content == "hello"

    msg_ai = AIMessage(content="world")
    serialized_ai = _serialize_message(msg_ai)
    assert serialized_ai == {"role": "ai", "content": "world"}
    
    deserialized_ai = _deserialize_message(serialized_ai)
    assert isinstance(deserialized_ai, AIMessage)
    assert deserialized_ai.content == "world"


def test_gemini_engine_uses_default_model_and_env_override(monkeypatch):
    svc = LLMService.__new__(LLMService)
    svc.gemini_api_key = "test-gemini"
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    with patch("app.services.llm_service.ChatGoogleGenerativeAI") as mock_chat_gemini:
        engine = svc._get_llm_engine("gemini", 0.5)

    assert engine is mock_chat_gemini.return_value
    mock_chat_gemini.assert_called_once_with(
        model="gemini-3.5-flash-lite",
        google_api_key="test-gemini",
        temperature=0.5,
        max_retries=1,
        timeout=30,
    )

    monkeypatch.setenv("GEMINI_MODEL", "gemini-4-hydrogen")
    with patch("app.services.llm_service.ChatGoogleGenerativeAI") as mock_chat_gemini:
        svc._get_llm_engine("gemini", 0.3)

    mock_chat_gemini.assert_called_once_with(
        model="gemini-4-hydrogen",
        google_api_key="test-gemini",
        temperature=0.3,
        max_retries=1,
        timeout=30,
    )


def test_groq_engine_uses_gpt_oss_120b_with_requested_temperature(monkeypatch):
    svc = LLMService.__new__(LLMService)
    svc.groq_api_key = "test"
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    with patch("app.services.llm_service.ChatGroq") as mock_chat_groq:
        engine = svc._get_llm_engine("groq", 0.25)

    assert engine is mock_chat_groq.return_value
    mock_chat_groq.assert_called_once_with(
        model="openai/gpt-oss-120b",
        groq_api_key="test",
        temperature=0.25,
        max_retries=0,
        request_timeout=30,
    )

    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    with patch("app.services.llm_service.ChatGroq") as mock_chat_groq:
        svc._get_llm_engine("groq", 0.1)

    mock_chat_groq.assert_called_once_with(
        model="llama-3.3-70b-versatile",
        groq_api_key="test",
        temperature=0.1,
        max_retries=0,
        request_timeout=30,
    )

@pytest.mark.asyncio
async def test_llm_service_fallback_behavior():
    with tempfile.TemporaryDirectory() as tmpdir:
        history_file = os.path.join(tmpdir, "chat_history.json")
        
        # Patch the history file path to be a temp file
        with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
            svc = LLMService()
            svc.history_file_path = history_file
            svc.locks = {}
            svc.gemini_api_key = ""
            svc.groq_api_key = ""
            svc.gemini_llm = MagicMock()
            svc.groq_llm = MagicMock()

            # Setup mock invoke to fail for Gemini and succeed for Groq
            async def mock_gemini_ainvoke(*args, **kwargs):
                raise ValueError("Gemini quota exceeded")

            async def mock_groq_ainvoke(*args, **kwargs):
                mock_response = MagicMock()
                mock_response.content = "Groq response"
                mock_response.tool_calls = None
                return mock_response

            svc.gemini_llm.ainvoke = mock_gemini_ainvoke
            svc.groq_llm.ainvoke = mock_groq_ainvoke
            # bind_tools()는 자기 자신을 반환하게 해서 위 ainvoke 목이 그대로 쓰이게 한다
            svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm
            svc.groq_llm.bind_tools = lambda tools: svc.groq_llm

            # Call generate_response
            reply, attachments = await svc.generate_response("session-1", "test prompt")

            # Should fall back and return Groq response
            assert reply == "Groq response"
            assert attachments == []
            
            # Check history saved
            history = svc._load_history_unsafe("session-1")
            assert len(history) == 2
            assert isinstance(history[0], HumanMessage)
            assert history[0].content == "test prompt"
            assert isinstance(history[1], AIMessage)
            assert history[1].content == "Groq response"

def test_channel_store():
    from app.utils.channel_settings import enable_free_response, disable_free_response, is_free_response_enabled

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_channels_file = os.path.join(tmpdir, "free_channels.json")
        with patch("app.utils.channel_settings.CHANNELS_PATH", temp_channels_file):
            # Initially false
            assert not is_free_response_enabled(999)
            
            # Enable it
            enable_free_response(999)
            assert is_free_response_enabled(999)
            
            # Disable it
            disable_free_response(999)
            assert not is_free_response_enabled(999)

def test_channel_settings():
    import tempfile
    from app.utils.channel_settings import get_channel_settings, set_channel_setting
    
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_settings_file = os.path.join(tmpdir, "channel_settings.json")
        with patch("app.utils.channel_settings.SETTINGS_PATH", temp_settings_file):
            # Default values
            settings = get_channel_settings(12345)
            assert settings["temperature"] == 0.7
            assert settings["model"] == "Gemini"
            
            # Set values
            set_channel_setting(12345, "temperature", 1.0)
            set_channel_setting(12345, "model", "Groq")
            
            # Read back
            settings = get_channel_settings(12345)
            assert settings["temperature"] == 1.0
            assert settings["model"] == "Groq"

@pytest.mark.asyncio
async def test_rp_skip_reply_when_judge_says_skip(tmp_path, monkeypatch):
    """제3자끼리의 대화로 판정되면 응답 없이(None) 대화 기록만 남긴다."""
    from app.utils import rp_store

    monkeypatch.setattr(rp_store, "ROOMS_PATH", str(tmp_path / "rp_rooms.json"))
    rp_store.start_room("rp-skip", opening="장면")

    with tempfile.TemporaryDirectory() as tmpdir:
        history_file = os.path.join(tmpdir, "chat_history.json")
        with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
            svc = LLMService()
            svc.history_file_path = history_file
            svc.locks = {}
            svc.gemini_api_key = "x"
            svc.groq_api_key = ""
            svc.gemini_llm = MagicMock()
            svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm

            async def mock_ainvoke(messages, stop=None):
                resp = MagicMock()
                resp.tool_calls = None
                if len(messages) == 1 and "REPLY 또는 SKIP" in str(messages[0].content):
                    resp.content = "SKIP"
                else:
                    resp.content = "이건 호출되면 안 됨"
                return resp

            svc.gemini_llm.ainvoke = mock_ainvoke

            reply, attachments = await svc.generate_response(
                "rp-skip", "다른사람: 안녕", author_name="관찰자"
            )

            assert reply is None
            assert attachments == []
            history = svc._load_history_unsafe("rp-skip")
            assert len(history) == 1
            assert isinstance(history[0], HumanMessage)


@pytest.mark.asyncio
async def test_rp_replies_when_judge_says_reply(tmp_path, monkeypatch):
    from app.utils import rp_store

    monkeypatch.setattr(rp_store, "ROOMS_PATH", str(tmp_path / "rp_rooms.json"))
    rp_store.start_room("rp-reply", opening="장면")

    with tempfile.TemporaryDirectory() as tmpdir:
        history_file = os.path.join(tmpdir, "chat_history.json")
        with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
            svc = LLMService()
            svc.history_file_path = history_file
            svc.locks = {}
            svc.gemini_api_key = "x"
            svc.groq_api_key = ""
            svc.gemini_llm = MagicMock()
            svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm

            async def mock_ainvoke(messages, stop=None):
                resp = MagicMock()
                resp.tool_calls = None
                if len(messages) == 1 and "REPLY 또는 SKIP" in str(messages[0].content):
                    resp.content = "REPLY"
                else:
                    resp.content = "정상 응답이야."
                return resp

            svc.gemini_llm.ainvoke = mock_ainvoke

            reply, attachments = await svc.generate_response(
                "rp-reply", "한태율아 뭐해", author_name="유저"
            )

            assert reply == "정상 응답이야."


@pytest.mark.asyncio
async def test_rp_direct_address_skips_judge(tmp_path, monkeypatch):
    """멘션/DM 등으로 직접 불렸으면 판정 없이 항상 응답한다."""
    from app.utils import rp_store

    monkeypatch.setattr(rp_store, "ROOMS_PATH", str(tmp_path / "rp_rooms.json"))
    rp_store.start_room("rp-direct", opening="장면")

    with tempfile.TemporaryDirectory() as tmpdir:
        history_file = os.path.join(tmpdir, "chat_history.json")
        with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
            svc = LLMService()
            svc.history_file_path = history_file
            svc.locks = {}
            svc.gemini_api_key = "x"
            svc.groq_api_key = ""
            svc.gemini_llm = MagicMock()
            svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm

            call_count = {"n": 0}

            async def mock_ainvoke(messages, stop=None):
                call_count["n"] += 1
                resp = MagicMock()
                resp.tool_calls = None
                resp.content = "직접 응답이야."
                return resp

            svc.gemini_llm.ainvoke = mock_ainvoke

            reply, attachments = await svc.generate_response(
                "rp-direct", "한태율아", author_name="유저", is_direct_address=True
            )

            assert reply == "직접 응답이야."
            assert call_count["n"] == 1  # 판정 호출 없이 바로 생성 1회만


@pytest.mark.asyncio
async def test_rp_retries_once_on_truncated_response(tmp_path, monkeypatch):
    from app.utils import rp_store

    monkeypatch.setattr(rp_store, "ROOMS_PATH", str(tmp_path / "rp_rooms.json"))
    rp_store.start_room("rp-retry", opening="장면")

    with tempfile.TemporaryDirectory() as tmpdir:
        history_file = os.path.join(tmpdir, "chat_history.json")
        with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
            svc = LLMService()
            svc.history_file_path = history_file
            svc.locks = {}
            svc.gemini_api_key = "x"
            svc.groq_api_key = ""
            svc.gemini_llm = MagicMock()
            svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm

            call_count = {"n": 0}

            async def mock_ainvoke(messages, stop=None):
                call_count["n"] += 1
                resp = MagicMock()
                resp.tool_calls = None
                resp.content = "그는 손을" if call_count["n"] == 1 else "그는 손을 내밀었다."
                return resp

            svc.gemini_llm.ainvoke = mock_ainvoke

            reply, attachments = await svc.generate_response(
                "rp-retry", "장면 진행해줘", author_name="유저", is_direct_address=True
            )

            assert reply == "그는 손을 내밀었다."
            assert call_count["n"] == 2


@pytest.mark.asyncio
async def test_llm_service_reset_history():
    from app.services.llm_service import LLMService
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_history_file = os.path.join(tmpdir, "chat_history.json")
        with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
            svc = LLMService()
            svc.history_file_path = temp_history_file
            svc.locks = {}
            
            # Write dummy history
            svc._save_history_unsafe("session-reset", [HumanMessage(content="hello")])
            assert len(svc._load_history_unsafe("session-reset")) == 1
            
            # Reset history
            await svc.reset_history("session-reset")
            assert len(svc._load_history_unsafe("session-reset")) == 0


@pytest.mark.parametrize("value, expected", [
    (None, False), ("", False), ("false", False), ("0", False),
    ("true", True), ("1", True), (" YES ", True), ("on", True),
])
def test_image_generation_flag_defaults_off(monkeypatch, value, expected):
    from app.config import is_image_generation_enabled
    if value is None:
        monkeypatch.delenv("ENABLE_IMAGE_GENERATION", raising=False)
    else:
        monkeypatch.setenv("ENABLE_IMAGE_GENERATION", value)
    assert is_image_generation_enabled() is expected


@pytest.mark.asyncio
@pytest.mark.parametrize("author_id, expect_agent_tools", [("42", True), ("7", False)])
async def test_agent_tools_are_owner_only(tmp_path, monkeypatch, author_id, expect_agent_tools):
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

        def bind_tools(tools):
            bound_names.extend(t.name for t in tools)
            return svc.gemini_llm

        async def ainvoke(*args, **kwargs):
            response = MagicMock()
            response.content = "ok"
            response.tool_calls = None
            return response

        svc.gemini_llm.bind_tools = bind_tools
        svc.gemini_llm.ainvoke = ainvoke
        reply, _ = await svc.generate_response("123", "작업 파일 확인하고 기억해줘", author_id=author_id, is_direct_address=True)

    assert reply == "ok"
    agent_tools = {"remember", "forget_memory", "schedule_reminder", "list_reminders",
                   "cancel_reminder", "load_skill", "read_file"}
    if expect_agent_tools:
        assert agent_tools <= set(bound_names)
    else:
        assert not agent_tools & set(bound_names)


@pytest.mark.asyncio
@pytest.mark.parametrize("followup", ["rate_limit", "empty", "tool_error"])
async def test_returns_tool_outcome_without_engine_fallback(tmp_path, monkeypatch, followup):
    from langchain_core.tools import tool

    memory_path = tmp_path / "MEMORY.md"
    monkeypatch.setattr("app.utils.memory_tool.MEMORY_PATH", str(memory_path))
    calls = {"gemini": 0, "groq": 0, "tool": 0}

    @tool
    def remember(note: str) -> str:
        """기억을 저장한다."""
        calls["tool"] += 1
        if followup == "tool_error":
            raise RuntimeError("private exception detail")
        memory_path.write_text(note, encoding="utf-8")
        return "기억했습니다."

    monkeypatch.setattr("app.services.llm_service.MEMORY_TOOLS", [remember])
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.history_file_path = str(tmp_path / "chat_history.json")
        svc.locks = {}
        svc.gemini_api_key = ""
        svc.groq_api_key = ""
        svc.owner_discord_id = "42"
        svc.owner_context_prompt = ""
        svc.gemini_llm, svc.groq_llm = MagicMock(), MagicMock()

        async def gemini_ainvoke(*args, **kwargs):
            calls["gemini"] += 1
            raise TimeoutError("primary deadline")

        async def groq_ainvoke(*args, **kwargs):
            calls["groq"] += 1
            if calls["groq"] == 1:
                return AIMessage(
                    content="", tool_calls=[
                        {"name": "remember", "args": {"note": "테스트 기억"}, "id": "c1"},
                    ],
                )
            if followup == "empty":
                return AIMessage(content="")
            raise ValueError("429 rate_limit_exceeded")

        svc.gemini_llm.ainvoke, svc.groq_llm.ainvoke = gemini_ainvoke, groq_ainvoke
        svc.gemini_llm.bind_tools = lambda tools: svc.gemini_llm
        svc.groq_llm.bind_tools = lambda tools: svc.groq_llm
        reply, _ = await svc.generate_response("123", "기억해", author_id="42", is_direct_address=True)

    assert calls == {"gemini": 1, "groq": 2, "tool": 1}
    assert "private exception detail" not in reply
    if followup == "tool_error":
        assert "실행 결과를 확인할 수 없어요" in reply
        assert not memory_path.exists()
    else:
        assert "기억했습니다." in reply
        assert memory_path.read_text(encoding="utf-8") == "테스트 기억"
    assert svc._load_history_unsafe("123")[-1].content == reply


@pytest.mark.asyncio
@pytest.mark.parametrize(("tool_name", "result", "expected"), [
    ("run_pc_command", "exit_code=1\nprivate command output", "PC 명령 종료 코드: 1"),
    ("forget_memory", "삭제했습니다: private memory content", "기억을 삭제했습니다."),
    ("schedule_reminder", "알림을 등록했습니다 [abc] 08:30 KST — private reminder content",
     "알림을 등록했습니다 [abc]"),
    ("run_pc_command", "오너가 승인하지 않아 실행하지 않았습니다", "오너가 승인하지 않아 실행하지 않았습니다"),
])
async def test_tool_outcome_is_safe_to_show_in_discord(tmp_path, monkeypatch, tool_name, result, expected):
    from langchain_core.tools import tool

    @tool(tool_name)
    def action() -> str:
        """도구 호출 결과를 반환한다."""
        return result

    monkeypatch.setattr("app.services.llm_service.MEMORY_TOOLS", [action])
    monkeypatch.setattr("app.services.llm_service.make_reminder_tools", lambda *_: [])
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.history_file_path = str(tmp_path / "chat_history.json")
        svc.locks = {}
        svc.gemini_api_key = ""
        svc.groq_api_key = ""
        svc.owner_discord_id = "42"
        svc.groq_llm = None
        svc.gemini_llm = MagicMock()
        bound = svc.gemini_llm.bind_tools.return_value
        bound.ainvoke = AsyncMock(side_effect=[
            AIMessage(content="", tool_calls=[{"name": tool_name, "args": {}, "id": "c1"}]),
            TimeoutError("followup timeout"),
        ])

        reply, _ = await svc.generate_response("123", "실행해", author_id="42", is_direct_address=True)

    assert expected in reply
    assert "private" not in reply
    assert svc._load_history_unsafe("123")[-1].content == reply


# --- 모델 카탈로그 (#22) ---------------------------------------------------------

def test_model_catalog_fits_discord_limits():
    from app.config import MODEL_CATALOG
    assert 1 <= len(MODEL_CATALOG) <= 25
    keys = [f"{p}:{m}" for p, m, _ in MODEL_CATALOG]
    assert len(set(keys)) == len(keys)
    assert all(p in {"gemini", "groq"} and len(label) <= 100 and len(k) <= 100
               for (p, _, label), k in zip(MODEL_CATALOG, keys))


@pytest.mark.parametrize("value, expected", [
    ("Gemini", ("gemini", "gemini-3.5-flash-lite")),
    ("Groq", ("groq", "openai/gpt-oss-120b")),
    ("gemini:gemini-3.5-flash", ("gemini", "gemini-3.5-flash")),
    ("groq:qwen/qwen3.8-27b", ("groq", "qwen/qwen3.8-27b")),
    ("gemini:not-in-catalog", ("gemini", "gemini-3.5-flash-lite")),
    ("groq:evil", ("groq", "openai/gpt-oss-120b")),
    ("", ("gemini", "gemini-3.5-flash-lite")),
])
def test_resolve_model_choice(value, expected, monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    from app.config import resolve_model_choice
    assert resolve_model_choice(value) == expected


def test_engine_uses_chosen_model_with_fast_fail():
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.gemini_api_key = "test"
        svc.groq_api_key = "test"
        gem = svc._get_llm_engine("gemini", 0.5, "gemini-3.5-flash")
        groq = svc._get_llm_engine("groq", 0.5, "qwen/qwen3.8-27b")
    assert gem.model.endswith("gemini-3.5-flash") and gem.max_retries == 1 and gem.timeout == 30
    assert groq.model_name == "qwen/qwen3.8-27b" and groq.max_retries == 0 and groq.request_timeout == 30
