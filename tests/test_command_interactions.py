from io import BytesIO
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.commands.bot_settings import BotSettingsCog
from app.commands.horoscope import (
    CompatibilityInviteView,
    HoroscopeCog,
    _build_compatibility_embed,
    _build_daily_energy_embed,
    _build_fortune_embed,
    _build_leaderboard_embed,
    _build_profile_embed,
    _build_ranking_embed,
    _build_stats_embed,
    _compatibility_request_content,
    _compatibility_request_ids,
    _complete_compatibility_request,
    _send_interaction_error,
    _send_stats,
    _registered_sign_message,
    _zodiac_select_options,
    _zodiac_label,
)


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 6, 12, 9, 0, tzinfo=KST)


def test_all_commands_and_zodiac_choices_are_registered():
    commands = {command.name: command for command in HoroscopeCog.__cog_app_commands__}
    settings_commands = {command.name: command for command in BotSettingsCog.__cog_app_commands__}

    assert set(commands) == {"운세순위", "운세", "운세통계", "별자리", "궁합", "리더보드", "오늘의기운"}
    assert set(settings_commands) == {"자유대화", "대화초기화", "생각수준", "모델선정", "정리", "상태", "비번생성"}
    assert len(commands["운세"].parameters[0].choices) == 12
    assert len(commands["운세통계"].parameters[0].choices) == 12
    assert [(parameter.name, len(parameter.choices)) for parameter in commands["별자리"].parameters] == [
        ("별자리", 12), ("생일", 0),
    ]
    assert [len(parameter.choices) for parameter in commands["궁합"].parameters] == [0, 12, 12]


def test_model_selection_choices_display_only_model_names():
    command = next(command for command in BotSettingsCog.__cog_app_commands__
                   if command.name == "모델선정")
    choices = {choice.value: choice.name for choice in command.parameters[0].choices}
    assert choices == {
        "gemini:gemini-3.8-flash": "Gemini 3.8 Flash",
        "gemini:gemini-3.7-flash": "Gemini 3.7 Flash",
        "gemini:gemini-3.6-flash": "Gemini 3.6 Flash",
        "gemini:gemini-3.5-flash": "Gemini 3.5 Flash",
        "gemini:gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
        "gemini:gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite",
        "gemini:gemini-3-flash-preview": "Gemini 3 Flash Preview",
        "gemini:gemini-2.5-flash": "Gemini 2.5 Flash",
        "gemini:gemini-flash-latest": "Gemini Flash Latest",
        "gemini:gemini-flash-lite-latest": "Gemini Flash-Lite Latest",
        "groq:openai/gpt-oss-120b": "GPT-OSS 120B",
        "groq:openai/gpt-oss-20b": "GPT-OSS 20B",
        "groq:qwen/qwen3.8-27b": "Qwen 3.8 27B",
    }


def test_daily_embeds_share_date_and_refresh_footer():
    fortune = _build_fortune_embed(
        "사자자리",
        {
            "rank": 1,
            "rank_delta": 2,
            "theme": "병오일 — 열정과 빛의 기운",
            "fortune": "좋은 하루입니다.",
            "lucky_item": "햇빛을 받아보세요",
            "lucky_extras": {"color": "빨강", "number": 7, "direction": "남쪽"},
        },
        NOW,
    )
    ranking = _build_ranking_embed(
        {
            "rankings": ["사자자리"],
            "theme": "병오일 — 열정과 빛의 기운",
            "fortunes": {"사자자리": "좋은 하루입니다."},
        },
        [],
        NOW,
    )
    energy = _build_daily_energy_embed(
        {
            "gan": "병",
            "ji": "오",
            "day_ohang": "화",
            "desc": "열정과 빛의 기운",
            "theme": "병오일 — 열정과 빛의 기운",
            "blessed": ["황소자리"],
            "challenged": ["천칭자리"],
        },
        NOW,
    )

    common_footer = "2026년 06월 12일 · KST 기준 · 매일 갱신"
    assert fortune.footer.text == common_footer
    assert ranking.footer.text == common_footer
    assert energy.footer.text == common_footer
    common_description = "✨ *병오일 — 열정과 빛의 기운*"
    assert fortune.description == common_description
    assert ranking.description == common_description
    assert energy.description == common_description


def test_zodiac_labels_use_consistent_spacing_and_emphasis():
    assert _zodiac_label("사자자리") == "♌ 사자자리"
    assert _zodiac_label("사자자리", bold=True) == "**♌ 사자자리**"
    assert _registered_sign_message("천칭자리") == "**♎ 천칭자리**로 등록했어요!"


def test_daily_energy_uses_josa_and_standard_zodiac_labels():
    embed = _build_daily_energy_embed(
        {
            "gan": "계",
            "ji": "해",
            "day_ohang": "수",
            "desc": "직관과 깊이의 기운",
            "theme": "계해일 — 직관과 깊이의 기운",
            "blessed": ["쌍둥이자리"],
            "challenged": ["사자자리"],
        },
        NOW,
    )

    assert embed.fields[0].name == "🌟 기운 받는 별자리 (수가 생하는 오행)"
    assert embed.fields[0].value == "♊ 쌍둥이자리"
    assert embed.fields[1].value == "♌ 사자자리"


def test_zodiac_select_options_share_labels_and_default_state():
    options = _zodiac_select_options("사자자리")

    assert len(options) == 12
    assert options[0].label == "양자리"
    assert [option.label for option in options if option.default] == ["사자자리"]


def test_monthly_embeds_share_month_and_zodiac_formatting():
    stats = {
        "total_days": 2,
        "start_day": "2026-06-11",
        "end_day": "2026-06-12",
        "avg_rank": 2.5,
        "rank_1_count": 1,
        "rank_12_count": 0,
        "daily": [("2026-06-11", 1), ("2026-06-12", 4)],
    }
    user = SimpleNamespace(
        display_name="테스터",
        display_avatar=SimpleNamespace(url="https://example.com/avatar.png"),
    )

    stats_embed = _build_stats_embed(stats, "사자자리", now=NOW)
    profile_embed = _build_profile_embed(user, "사자자리", stats)
    leaderboard_embed = _build_leaderboard_embed(
        "테스트 서버",
        [{
            "user_id": 1,
            "sign": "사자자리",
            "avg_rank": 2.5,
            "rank_1_count": 1,
            "total_days": 2,
        }],
        {1: "테스터"},
        NOW,
    )

    assert stats_embed.title == "♌ 사자자리 · 2026년 6월 통계"
    assert profile_embed.fields[0].value == "**♌ 사자자리**"
    assert "2026년 6월" in leaderboard_embed.title
    assert "♌ 사자자리" in leaderboard_embed.fields[0].value


def test_compatibility_embed_uses_standard_zodiac_labels():
    embed = _build_compatibility_embed(
        "사자자리",
        "물병자리",
        {"emoji": "⚡", "score": 55, "relation": "상극", "description": "테스트 풀이"},
        "사용자1",
        "사용자2",
    )

    assert embed.description == "**♌ 사자자리 (사용자1)**  ×  **♒ 물병자리 (사용자2)**"


def test_compatibility_invite_view_is_persistent():
    view = CompatibilityInviteView()

    assert view.timeout is None
    assert {item.custom_id for item in view.children} == {
        "yh:compat_sign",
        "yh:compat_birthday",
    }


def test_compatibility_request_ids_follow_content_order():
    message = SimpleNamespace(content=_compatibility_request_content(100, 200))

    assert _compatibility_request_ids(message) == (100, 200)


@pytest.mark.asyncio
async def test_compatibility_request_only_allows_target():
    message = SimpleNamespace(
        content=_compatibility_request_content(100, 200),
        mentions=[],
    )
    interaction = SimpleNamespace(
        message=message,
        user=SimpleNamespace(id=300, display_name="다른 사람"),
        response=SimpleNamespace(send_message=AsyncMock()),
    )

    await _complete_compatibility_request(interaction, "사자자리")

    interaction.response.send_message.assert_awaited_once_with(
        "궁합 요청을 받은 상대만 등록할 수 있어요.",
        ephemeral=True,
    )


@pytest.mark.asyncio
async def test_compatibility_request_registers_target_and_edits_message():
    requester = SimpleNamespace(id=100, display_name="요청자")
    target = SimpleNamespace(id=200, display_name="상대")
    message = SimpleNamespace(
        content=_compatibility_request_content(requester.id, target.id),
        mentions=[requester, target],
        edit=AsyncMock(),
    )
    interaction = SimpleNamespace(
        message=message,
        user=target,
        guild=None,
        client=SimpleNamespace(
            user=SimpleNamespace(id=999),
            get_user=lambda user_id: requester if user_id == requester.id else None,
        ),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )

    with (
        patch("app.commands.horoscope_ui.get_zodiac", return_value="사자자리"),
        patch("app.commands.horoscope_ui.set_zodiac") as set_zodiac,
        patch(
            "app.commands.horoscope_ui.get_compatibility",
            return_value={
                "emoji": "⚡", "score": 55, "relation": "상극", "description": "테스트 풀이",
            },
        ),
    ):
        await _complete_compatibility_request(interaction, "물병자리")

    set_zodiac.assert_called_once_with(target.id, "물병자리")
    interaction.response.defer.assert_awaited_once_with(ephemeral=True)
    message.edit.assert_awaited_once()
    assert message.edit.await_args.kwargs["content"] is None
    assert message.edit.await_args.kwargs["view"] is None
    interaction.followup.send.assert_awaited_once_with(
        "**♒ 물병자리**로 등록했어요!",
        ephemeral=True,
    )


@pytest.mark.asyncio
async def test_send_stats_is_public_and_defers_before_generating_chart():
    events = []
    response = SimpleNamespace(
        defer=AsyncMock(side_effect=lambda **kwargs: events.append("defer")),
    )
    interaction = SimpleNamespace(
        response=response,
        edit_original_response=AsyncMock(side_effect=lambda **kwargs: events.append("edit")),
    )
    stats = {
        "total_days": 1,
        "start_day": "2026-06-12",
        "end_day": "2026-06-12",
        "avg_rank": 3.0,
        "rank_1_count": 0,
        "rank_12_count": 0,
        "daily": [("2026-06-12", 3)],
    }

    async def fake_to_thread(*args):
        events.append("chart")
        return BytesIO(b"chart")

    with (
        patch("app.commands.horoscope_ui.get_sign_stats", return_value=stats),
        patch("app.commands.horoscope_ui.asyncio.to_thread", side_effect=fake_to_thread),
    ):
        await _send_stats(interaction, "사자자리")

    assert events == ["defer", "chart", "edit"]
    response.defer.assert_awaited_once_with(thinking=True)


@pytest.mark.asyncio
async def test_fortune_stats_command_defaults_to_registered_sign():
    cog = SimpleNamespace()
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=42),
        response=SimpleNamespace(send_message=AsyncMock()),
    )

    with (
        patch("app.commands.horoscope.get_zodiac", return_value="사자자리"),
        patch("app.commands.horoscope._send_stats", new=AsyncMock()) as send_stats,
    ):
        await HoroscopeCog.fortune_stats.callback(cog, interaction)

    send_stats.assert_awaited_once_with(interaction, "사자자리", user=interaction.user)
    interaction.response.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_fortune_stats_command_uses_explicit_sign_without_user():
    cog = SimpleNamespace()
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=42),
        response=SimpleNamespace(send_message=AsyncMock()),
    )

    with patch("app.commands.horoscope._send_stats", new=AsyncMock()) as send_stats:
        await HoroscopeCog.fortune_stats.callback(cog, interaction, "물병자리")

    send_stats.assert_awaited_once_with(interaction, "물병자리", user=None)


@pytest.mark.asyncio
async def test_fortune_stats_command_prompts_registration_when_unset():
    cog = SimpleNamespace()
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=42),
        response=SimpleNamespace(send_message=AsyncMock()),
    )

    with (
        patch("app.commands.horoscope.get_zodiac", return_value=None),
        patch("app.commands.horoscope._send_stats", new=AsyncMock()) as send_stats,
    ):
        await HoroscopeCog.fortune_stats.callback(cog, interaction)

    send_stats.assert_not_awaited()
    interaction.response.send_message.assert_awaited_once()
    assert interaction.response.send_message.await_args.kwargs["ephemeral"] is True


@pytest.mark.asyncio
async def test_interaction_error_does_not_expose_exception_details():
    response = SimpleNamespace(
        is_done=lambda: False,
        send_message=AsyncMock(),
    )
    interaction = SimpleNamespace(response=response)

    await _send_interaction_error(interaction)

    message = response.send_message.await_args.args[0]
    assert "오류" in message
    assert "Exception" not in message
