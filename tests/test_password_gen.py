"""저장 없는 암호학적 난수 비밀번호 생성기(/비번생성) 테스트."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.commands.bot_settings import BotSettingsCog
from app.utils.password_gen import DEFAULT_SPECIAL, generate_password, sanitize_special_chars


def test_generate_password_meets_default_4_categories_and_length():
    pw = generate_password(24, DEFAULT_SPECIAL)
    assert len(pw) == 24
    assert any(c.isupper() for c in pw)
    assert any(c.islower() for c in pw)
    assert any(c.isdigit() for c in pw)
    assert any(c in DEFAULT_SPECIAL for c in pw)


def test_generate_password_without_special_chars_and_bounds():
    pw = generate_password(16, "없음")
    assert len(pw) == 16
    assert pw.isalnum()
    assert sanitize_special_chars("`\\!@") == "!@"

    with pytest.raises(ValueError):
        generate_password(4)


@pytest.mark.asyncio
async def test_create_password_command_replies_ephemeral():
    cog = BotSettingsCog(MagicMock())
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=1),
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await cog.create_password.callback(cog, interaction, 길이=16, 특수문자="!@#$")

    kwargs = interaction.response.send_message.await_args.kwargs
    sent = interaction.response.send_message.await_args.args[0]
    assert kwargs["ephemeral"] is True
    assert sent.startswith("```\n") and sent.endswith("\n```")
    assert len(sent.splitlines()[1]) == 16
