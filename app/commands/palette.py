"""이미지·아바타에서 색상 팔레트 PNG 카드를 생성하고 하트 이모지와 연동하는 명령(/팔레트)."""
from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

from app.utils.error_dm import send_error_dm
from app.utils.heart_engine import render_heart
from app.utils.palette_engine import extract_palette, render_palette_card
from app.utils.web_tools import safe_fetch_bytes

log = logging.getLogger(__name__)

_MAX_ATTACHMENT_BYTES = 10_000_000
_MAX_URL_IMAGE_BYTES = 8_000_000


class _HeartColorButton(discord.ui.Button):
    def __init__(self, hex_code: str, *, row: int = 0) -> None:
        super().__init__(label=f"♥ {hex_code}", style=discord.ButtonStyle.secondary, row=row)
        self.hex_code = hex_code

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(thinking=True)
        try:
            buf = await asyncio.to_thread(render_heart, self.hex_code)
        except Exception as exc:
            log.exception("팔레트 하트 생성 실패: color=%s", self.hex_code)
            await interaction.followup.send("❌ 하트 생성 중 오류가 났어요.")
            await send_error_dm(interaction.user, "하트 생성 오류", exc)
            return

        name = self.hex_code.lstrip("#").lower() + "_heart"
        await interaction.followup.send(
            f"✅ `{name}`",
            file=discord.File(buf, filename=f"{name}.png"),
        )


class PaletteHeartView(discord.ui.View):
    """추출된 색상 수에 맞춰 하트 이모지 버튼을 배치하는 뷰."""

    def __init__(self, hex_colors: list[str]) -> None:
        super().__init__(timeout=300)
        colors = hex_colors[:25]
        per_row = 5 if len(colors) <= 5 else min(5, (len(colors) + 1) // 2)
        for idx, hex_code in enumerate(colors):
            self.add_item(_HeartColorButton(hex_code, row=idx // per_row))


class PaletteCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(
        name="팔레트",
        description="이미지·URL·유저 아바타의 대표 색상 팔레트 PNG를 만들어줍니다.",
    )
    @app_commands.describe(
        이미지="색상을 추출할 첨부 이미지",
        유저="아바타 색상을 추출할 유저 (미입력 시 본인)",
        url="공개 이미지 URL (http/https)",
        개수="추출할 색상 개수 (기본 5, 3~8)",
    )
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def extract_color_palette(
        self,
        interaction: discord.Interaction,
        이미지: discord.Attachment | None = None,
        유저: discord.User | None = None,
        url: str = "",
        개수: app_commands.Range[int, 3, 8] = 5,
    ) -> None:
        await interaction.response.defer(thinking=True)

        raw_url = (url or "").strip()
        try:
            if 이미지 is not None:
                if 이미지.size > _MAX_ATTACHMENT_BYTES:
                    await interaction.followup.send("❌ 이미지는 10MB 이하만 가능해요.")
                    return
                image_bytes = await 이미지.read()
            elif raw_url:
                _final, ctype, image_bytes = await safe_fetch_bytes(raw_url, max_bytes=_MAX_URL_IMAGE_BYTES)
                if ctype and not ctype.startswith("image/") and "octet-stream" not in ctype:
                    await interaction.followup.send("❌ 이미지 URL만 사용할 수 있어요.")
                    return
            else:
                target = 유저 or interaction.user
                avatar = target.display_avatar.with_format("png").with_size(256)
                image_bytes = await avatar.read()
        except ValueError as exc:
            await interaction.followup.send(f"❌ {exc}")
            return
        except Exception as exc:
            log.exception("팔레트 이미지 로드 실패")
            await interaction.followup.send("❌ 이미지를 불러오지 못했어요.")
            await send_error_dm(interaction.user, "팔레트 이미지 로드 오류", exc)
            return

        try:
            colors = await asyncio.to_thread(extract_palette, image_bytes, 개수)
            card_buf = await asyncio.to_thread(render_palette_card, colors)
        except ValueError as exc:
            await interaction.followup.send(f"❌ {exc}")
            return
        except Exception as exc:
            log.exception("팔레트 추출 실패")
            await interaction.followup.send("❌ 색상을 추출하지 못했어요.")
            await send_error_dm(interaction.user, "팔레트 추출 오류", exc)
            return

        hex_list = [c for c, _pct in colors]
        hex_line = " ".join(f"`{c}`" for c in hex_list)
        view = PaletteHeartView(hex_list)
        await interaction.followup.send(
            f"🎨 **팔레트**\n{hex_line}",
            file=discord.File(card_buf, filename="palette.png"),
            view=view,
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(PaletteCog(bot))
