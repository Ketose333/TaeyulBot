"""오류 상세 DM 전송(오너/비오너 분리·시크릿 마스킹·DM 비허용 무시)과 봇 메시지 간소화 테스트."""
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord
import pytest
from langchain_core.messages import AIMessage

from app.commands.bot_settings import BotSettingsCog
from app.services.chat_orchestrator import handle_message
from app.services.llm_service import LLMService
from app.utils.error_dm import format_error_detail, redact_error_text, send_error_dm


def test_redact_error_text_masks_keys_headers_and_runtime_secrets(monkeypatch):
    monkeypatch.setenv("RUNNER_TOKEN", "runner-secret-token-value-9876543210")
    raw = (
        "403 error at https://generativelanguage.googleapis.com/v1beta/models?key=AIza" "SyDummyTestKey000000000000000000000 "
        "x-goog-api-key: AQ." "DummyTestKey0000000000000000000000000000000000 "
        "Authorization: Basic ZHVtbXk6ZHVtbXkxMjM0NTY= "
        "Authorization: Bearer dummytokenvalue12345 "
        "lsv2_pt_000000000000000000000000 "
        "runner-secret-token-value-9876543210 "
        "-----BEGIN PRIVATE KEY-----\nDUMMYPRIVATEKEYBODY000000000000"
    )
    masked = redact_error_text(raw)
    assert "AIzaSy" not in masked
    assert "AQ.DummyTestKey" not in masked
    assert "ZHVtbXk6ZHVtbXkxMjM0NTY=" not in masked
    assert "dummytokenvalue12345" not in masked
    assert "lsv2_pt_" not in masked
    assert "runner-secret-token-value-9876543210" not in masked
    assert "DUMMYPRIVATEKEYBODY000000000000" not in masked
    assert "[REDACTED]" in masked


def test_format_error_detail_truncates_and_escapes_code_fences():
    exc = RuntimeError("```boom``` " + "x" * 2000)
    text = format_error_detail("LLM 응답 오류", exc, limit=200)
    assert "⚠️ **LLM 응답 오류**" in text
    assert "'''boom'''" in text
    assert text.endswith("…\n```")


@pytest.mark.asyncio
async def test_send_error_dm_ignores_forbidden_when_dm_disabled(monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "123")
    user = SimpleNamespace(
        id=123,
        bot=False,
        send=AsyncMock(side_effect=discord.Forbidden(MagicMock(status=403, reason="Forbidden"), "Cannot send DM")),
    )
    ok = await send_error_dm(user, "LLM 응답 오류", RuntimeError("429 quota exceeded"))
    assert ok is False
    user.send.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_error_dm_gates_raw_details_to_owner_only(monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "999")
    owner = SimpleNamespace(id=999, bot=False, send=AsyncMock())
    guest = SimpleNamespace(id=123, bot=False, send=AsyncMock())
    exc = RuntimeError("resvg 바이너리를 찾을 수 없습니다: /home/ubuntu/secret/path")

    await send_error_dm(owner, "이모지 생성 오류", exc)
    await send_error_dm(guest, "이모지 생성 오류", exc)

    owner_dm = owner.send.await_args.args[0]
    guest_dm = guest.send.await_args.args[0]
    assert "/home/ubuntu/secret/path" in owner_dm
    assert "/home/ubuntu/secret/path" not in guest_dm
    assert "일시적인 내부 오류" in guest_dm


@pytest.mark.asyncio
async def test_handle_message_sends_error_detail_dm_to_owner_and_keeps_channel_clean(monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "123")

    @asynccontextmanager
    async def _typing():
        yield

    bot = SimpleNamespace(
        user=SimpleNamespace(display_name="한태율", name="taeyul"),
        llm_service=SimpleNamespace(
            owner_discord_id="123",
            generate_response=AsyncMock(
                side_effect=RuntimeError("LLM 호출 실패 (gemini:gemini-3.8-flash: 429 RESOURCE_EXHAUSTED)")
            ),
        ),
    )
    author = SimpleNamespace(id=123, display_name="사용자", bot=False, send=AsyncMock())
    message = SimpleNamespace(
        clean_content="안녕",
        author=author,
        channel=SimpleNamespace(id=999, typing=_typing),
        reply=AsyncMock(),
    )

    await handle_message(bot, message, is_dm=False, is_mentioned=True)

    message.reply.assert_awaited_once_with("❌ LLM 응답 중 오류가 발생했어요.")
    author.send.assert_awaited_once()
    dm_text = author.send.await_args.args[0]
    assert "LLM 응답 오류" in dm_text
    assert "429 RESOURCE_EXHAUSTED" in dm_text


@pytest.mark.asyncio
async def test_handle_message_still_sends_dm_when_channel_reply_fails(monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "123")

    @asynccontextmanager
    async def _typing():
        yield

    bot = SimpleNamespace(
        user=SimpleNamespace(display_name="한태율", name="taeyul"),
        llm_service=SimpleNamespace(
            owner_discord_id="123",
            generate_response=AsyncMock(side_effect=RuntimeError("504 Deadline Exceeded")),
        ),
    )
    author = SimpleNamespace(id=123, display_name="사용자", bot=False, send=AsyncMock())
    message = SimpleNamespace(
        clean_content="안녕",
        author=author,
        channel=SimpleNamespace(id=999, typing=_typing),
        reply=AsyncMock(side_effect=discord.Forbidden(MagicMock(status=403, reason="Forbidden"), "No perms")),
    )

    await handle_message(bot, message, is_dm=False, is_mentioned=True)
    author.send.assert_awaited_once()
    assert "504 Deadline Exceeded" in author.send.await_args.args[0]


@pytest.mark.asyncio
async def test_llm_service_records_empty_fallback_alongside_primary_error(tmp_path):
    with patch("app.services.llm_service.LLMService.__init__", lambda self: None):
        svc = LLMService()
        svc.history_file_path = str(tmp_path / "chat_history.json")
        svc.locks = {}
        svc.gemini_api_key = ""
        svc.groq_api_key = ""
        svc.owner_discord_id = ""
        svc.owner_context_prompt = ""

        async def fail_gemini(*args, **kwargs):
            raise TimeoutError("504 Deadline Exceeded")

        async def empty_groq(*args, **kwargs):
            return AIMessage(content="")

        gemini_engine = MagicMock()
        gemini_engine.ainvoke = fail_gemini
        gemini_engine.bind_tools = lambda tools: gemini_engine
        groq_engine = MagicMock()
        groq_engine.ainvoke = empty_groq
        groq_engine.bind_tools = lambda tools: groq_engine
        svc.gemini_llm = gemini_engine
        svc.groq_llm = groq_engine

        with pytest.raises(RuntimeError) as exc_info:
            await svc.generate_response("123", "안녕", author_id="1", is_direct_address=True)

        msg = str(exc_info.value)
        assert "504 Deadline Exceeded" in msg
        assert "응답이 비어 있습니다." in msg


@pytest.mark.asyncio
async def test_model_selection_reply_is_concise_without_fallback_notice(tmp_path, monkeypatch):
    monkeypatch.setattr("app.utils.channel_settings.SETTINGS_PATH", str(tmp_path / "channel_settings.json"))
    cog = BotSettingsCog(MagicMock())
    interaction = SimpleNamespace(
        guild=None,
        channel=SimpleNamespace(id=777),
        user=SimpleNamespace(id=1),
        response=SimpleNamespace(send_message=AsyncMock()),
    )

    await cog.configure_model_selection.callback(cog, interaction, "gemini:gemini-3.8-flash")

    sent = interaction.response.send_message.await_args.args[0]
    assert "Gemini 3.8 Flash" in sent
    assert "전환됩니다" not in sent
    assert "30초" not in sent


def test_hardcoded_user_messages_fit_mobile_line_width():
    """하드코딩된 봇 메시지는 모바일 한 줄(한글 전각 26자 폭)을 넘지 않아야 한다."""
    import ast
    import unicodedata
    from pathlib import Path

    max_width = 26.0

    def display_width(text: str) -> float:
        clean = text.replace("**", "").replace("*", "").replace("`", "")
        return sum(1.0 if unicodedata.east_asian_width(ch) in ("W", "F") else 0.55 for ch in clean)

    send_methods = {"send_message", "send", "reply", "_send_interaction_error"}
    targets = [
        "app/commands/bot_settings.py",
        "app/commands/emoji.py",
        "app/commands/horoscope.py",
        "app/commands/horoscope_ui.py",
        "app/commands/palette.py",
        "app/commands/roleplay.py",
        "app/commands/suno.py",
        "app/commands/web_tools_cmd.py",
        "app/services/chat_orchestrator.py",
    ]
    root = Path(__file__).resolve().parent.parent
    violations = []
    for rel in targets:
        tree = ast.parse((root / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn_name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if fn_name not in send_methods:
                continue
            for arg in list(node.args) + [kw.value for kw in node.keywords if kw.arg in ("content", "message")]:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    for line in arg.value.splitlines():
                        w = display_width(line)
                        if w > max_width:
                            violations.append(f"{rel}:{arg.lineno} (w={w:.1f}): {line}")

    # 비오너 안전 오류 DM 문구도 함께 검증
    from app.utils.error_dm import _classify_safe_error
    for exc in (TimeoutError("504"), RuntimeError("429"), RuntimeError("503"), RuntimeError("other")):
        for line in _classify_safe_error(exc).splitlines():
            w = display_width(line)
            if w > max_width:
                violations.append(f"error_dm._classify_safe_error (w={w:.1f}): {line}")

    # /모델선정 13개 모델 전체 출력 폭 검증
    from app.config import MODEL_CATALOG, model_display_name
    for provider, model_id, _label in MODEL_CATALOG:
        line = f"🔮 **모델:** **{model_display_name(provider, model_id)}**"
        w = display_width(line)
        if w > max_width:
            violations.append(f"/모델선정 {provider}:{model_id} (w={w:.1f}): {line}")

    assert violations == []
