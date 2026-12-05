from __future__ import annotations

import os

import discord
from discord import app_commands
from discord.ext import commands

from app.config import (
    MODEL_CATALOG,
    OPENAI_COMPAT_PROVIDERS,
    model_display_name,
    resolve_model_choice,
)


class BotSettingsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="자유대화", description="이 채널에서 멘션 없이도 봇이 모든 메시지에 응답하도록 설정합니다.")
    @app_commands.describe(설정="켜기(True) 또는 끄기(False)")
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.allowed_installs(guilds=True, users=False)
    @app_commands.allowed_contexts(guilds=True, dms=False, private_channels=False)
    async def configure_free_response(
        self,
        interaction: discord.Interaction,
        설정: bool,
    ) -> None:
        if not interaction.guild:
            await interaction.response.send_message(
                "이 명령어는 서버 채널에서만 사용할 수 있습니다.",
                ephemeral=True,
            )
            return

        from app.utils.channel_settings import enable_free_response, disable_free_response

        channel_id = interaction.channel.id
        if 설정:
            enable_free_response(channel_id)
            await interaction.response.send_message(
                f"🔮 **자유 대화가 켜졌습니다.** ({interaction.channel.mention})",
                ephemeral=False,
            )
        else:
            disable_free_response(channel_id)
            await interaction.response.send_message(
                "🔮 **자유 대화가 꺼졌습니다.**",
                ephemeral=False,
            )

    @app_commands.command(name="대화초기화", description="현재 채널 또는 DM에서의 AI 대화 기억을 초기화합니다.")
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def reset_chat_history(self, interaction: discord.Interaction) -> None:
        session_id = str(interaction.channel.id)
        await interaction.client.llm_service.reset_history(session_id)
        await interaction.response.send_message(
            "🔮 **대화 기억이 초기화되었습니다.**",
            ephemeral=False,
        )

    @app_commands.command(name="생각수준", description="현재 채널 또는 DM에서 AI의 생각 수준(답변의 창의성)을 설정합니다.")
    @app_commands.describe(수준="AI 답변의 창의성 및 논리성 수준 선택")
    @app_commands.choices(수준=[
        app_commands.Choice(name="논리적", value="logical"),
        app_commands.Choice(name="일반적", value="normal"),
        app_commands.Choice(name="창의적", value="creative")
    ])
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def configure_thinking_level(
        self,
        interaction: discord.Interaction,
        수준: str,
    ) -> None:
        if interaction.guild:
            permissions = interaction.channel.permissions_for(interaction.user)
            if not permissions.manage_channels:
                await interaction.response.send_message(
                    "채널 관리 권한이 필요합니다.",
                    ephemeral=True,
                )
                return

        from app.utils.channel_settings import set_channel_setting

        temp_map = {"logical": 0.2, "normal": 0.7, "creative": 1.0}
        temp_name_map = {"logical": "논리적 (0.2)", "normal": "일반적 (0.7)", "creative": "창의적 (1.0)"}

        channel_id = interaction.channel.id
        set_channel_setting(channel_id, "temperature", temp_map[수준])

        await interaction.response.send_message(
            f"🔮 **생각 수준:** **{temp_name_map[수준]}**"
        )

    @app_commands.command(
        name="모델선정",
        description="이 채널(또는 DM)의 주력 AI 모델을 고릅니다.",
    )
    @app_commands.describe(모델="이 채널에서 사용할 모델")
    @app_commands.choices(모델=[
        app_commands.Choice(name=label, value=f"{provider}:{model}") for provider, model, label in MODEL_CATALOG
    ])
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def configure_model_selection(
        self,
        interaction: discord.Interaction,
        모델: str,
    ) -> None:
        if interaction.guild:
            permissions = interaction.channel.permissions_for(interaction.user)
            if not permissions.manage_channels:
                await interaction.response.send_message(
                    "채널 관리 권한이 필요합니다.",
                    ephemeral=True,
                )
                return

        from app.utils.channel_settings import set_channel_setting

        channel_id = interaction.channel.id
        provider, model_id = resolve_model_choice(모델)
        set_channel_setting(channel_id, "model", f"{provider}:{model_id}")

        await interaction.response.send_message(
            f"🔮 **모델:** **{model_display_name(provider, model_id)}**"
        )

    @app_commands.command(
        name="정리",
        description="이 채널 또는 DM에서 봇이 보낸 메시지를 정리합니다.",
    )
    @app_commands.describe(
        개수="삭제할 봇 메시지 개수 (기본 20, 최대 100)",
        기억초기화="AI 대화 기억도 함께 초기화할지 선택",
    )
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def clean_bot_messages(
        self,
        interaction: discord.Interaction,
        개수: app_commands.Range[int, 1, 100] = 20,
        기억초기화: bool = False,
    ) -> None:
        channel = interaction.channel
        if interaction.guild is not None:
            owner_id = (os.getenv("OWNER_DISCORD_ID") or "").strip()
            is_owner = bool(owner_id and str(interaction.user.id) == owner_id)
            perms = channel.permissions_for(interaction.user) if channel and hasattr(channel, "permissions_for") else None
            if not is_owner and not (perms and perms.manage_messages):
                await interaction.response.send_message(
                    "메시지 관리 권한이 필요합니다.",
                    ephemeral=True,
                )
                return

        if channel is None or not hasattr(channel, "history"):
            await interaction.response.send_message(
                "이 채널의 메시지를 조회할 수 없습니다.",
                ephemeral=True,
            )
            return

        bot_user = getattr(interaction.client, "user", None)
        bot_id = getattr(bot_user, "id", None)
        if bot_id is None:
            await interaction.response.send_message(
                "봇 정보를 확인할 수 없습니다.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        deleted = 0
        failed = 0
        history_interrupted = False
        try:
            async for msg in channel.history(limit=min(개수 * 3, 300)):
                if deleted >= 개수:
                    break
                if getattr(msg.author, "id", None) != bot_id:
                    continue
                try:
                    await msg.delete()
                    deleted += 1
                except discord.NotFound:
                    continue
                except discord.Forbidden:
                    failed += 1
                    break
                except discord.HTTPException:
                    failed += 1
        except discord.HTTPException:
            if deleted == 0:
                await interaction.followup.send(
                    "메시지를 불러올 수 없습니다.",
                    ephemeral=True,
                )
                return
            history_interrupted = True

        extra_lines = []
        if 기억초기화:
            await interaction.client.llm_service.reset_history(str(channel.id))
            extra_lines.append("대화 기억도 초기화했습니다.")
        if failed:
            extra_lines.append(f"삭제 실패 {failed}건")
        if history_interrupted:
            extra_lines.append("일부 메시지 조회 중단")
        suffix = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
        await interaction.followup.send(
            f"🔮 **봇 메시지 {deleted}개를 삭제했습니다.**{suffix}",
            ephemeral=True,
        )

    @app_commands.command(
        name="상태",
        description="봇의 모델·공급자·실행기·최근 오류 상태를 확인합니다 (오너 전용).",
    )
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def show_status(self, interaction: discord.Interaction) -> None:
        owner_id = (os.getenv("OWNER_DISCORD_ID") or "").strip()
        if not owner_id or str(interaction.user.id) != owner_id:
            await interaction.response.send_message(
                "오너만 사용할 수 있습니다.",
                ephemeral=True,
            )
            return

        from app.utils import reminder_store, rp_store
        from app.utils.channel_settings import get_channel_settings, is_free_response_enabled

        channel_id = interaction.channel.id if interaction.channel else 0
        settings = get_channel_settings(channel_id)
        provider, model_id = resolve_model_choice(settings["model"])
        free_chat = is_free_response_enabled(channel_id)
        rp_active = rp_store.is_active(str(channel_id))

        llm_service = getattr(interaction.client, "llm_service", None)
        gemini_on = bool(getattr(llm_service, "gemini_api_key", "").strip())
        groq_on = bool(getattr(llm_service, "groq_api_key", "").strip())
        provider_items = [
            f"Gemini {'ON' if gemini_on else 'OFF'}",
            f"Groq {'ON' if groq_on else 'OFF'}",
        ]
        for _pid, label, key_env, _m_env, _default_m, _url in OPENAI_COMPAT_PROVIDERS:
            if (os.getenv(key_env) or "").strip():
                provider_items.append(f"{label} ON")

        runner_hub = getattr(interaction.client, "runner_hub", None)
        if runner_hub is not None and runner_hub.connected:
            runner_text = f"연결됨 (명령 {len(runner_hub.commands)}개)"
        else:
            runner_text = "미연결"

        reminders_count = len(reminder_store._load(reminder_store.REMINDERS_PATH))
        failures = list(getattr(llm_service, "recent_failures", ()))[-5:]
        failure_text = (
            "\n".join(f"- `{ts}` {eng}: {tag}" for ts, eng, tag in reversed(failures))
            if failures
            else "없음"
        )

        active_cd = llm_service.active_cooldowns() if llm_service and hasattr(llm_service, "active_cooldowns") else []
        cooldown_line = (
            ["**쿨다운:**\n" + "\n".join(f"- `{name}` ({sec}s)" for name, sec in active_cd)]
            if active_cd
            else []
        )

        lines = [
            f"**모델:** {model_display_name(provider, model_id)} (`{settings['temperature']}`)",
            f"**모드:** 자유대화 `{'ON' if free_chat else 'OFF'}` · RP `{'ON' if rp_active else 'OFF'}`",
            f"**공급자:** {' · '.join(provider_items)}",
            *cooldown_line,
            f"**PC 실행기:** {runner_text}",
            f"**예약 알림:** {reminders_count}건",
            f"**최근 실패:**\n{failure_text}",
        ]
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(
        name="비번생성",
        description="비밀번호를 저장하지 않고 즉석 생성합니다 (나만 보기).",
    )
    @app_commands.describe(
        길이="비밀번호 길이 (기본 24, 8~64자)",
        특수문자="사용할 특수문자 (미사용 시 '없음' 입력)",
    )
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def create_password(
        self,
        interaction: discord.Interaction,
        길이: app_commands.Range[int, 8, 64] = 24,
        특수문자: str = "!@#$%^&*_-+=",
    ) -> None:
        from app.utils.password_gen import generate_password, sanitize_special_chars

        try:
            password = generate_password(길이, 특수문자)
        except ValueError as exc:
            await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
            return

        used_special = sanitize_special_chars(특수문자)
        kind = "대·소·숫·특" if used_special else "대·소·숫"
        await interaction.response.send_message(
            f"🔐 **생성 완료 ({길이}자 · {kind})**\n```\n{password}\n```\n저장되지 않습니다.",
            ephemeral=True,
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(BotSettingsCog(bot))
