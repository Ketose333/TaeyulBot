from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from app.config import (
    MODEL_CATALOG,
    model_label,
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
            f"🔮 **주력 AI 모델:** **{model_label(provider, model_id)}**"
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(BotSettingsCog(bot))
