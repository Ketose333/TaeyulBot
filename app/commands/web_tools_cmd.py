"""웹/RSS 감시 명령 그룹(/감시)과 대화·메시지 요약 명령(/요약, 우클릭 요약하기)."""
from __future__ import annotations

import logging
import os

import discord
from discord import app_commands
from discord.ext import commands

from app.services.watch_scheduler import check_all_watches
from app.utils import watch_store
from app.utils.discord_reply import truncate_for_discord
from app.utils.error_dm import send_error_dm
from app.utils.web_tools import safe_fetch_text

log = logging.getLogger(__name__)


def _is_owner(user_id: int) -> bool:
    owner_id = (os.getenv("OWNER_DISCORD_ID") or "").strip()
    return bool(owner_id and str(user_id) == owner_id)


class WatchGroup(app_commands.Group):
    def __init__(self) -> None:
        super().__init__(name="감시", description="웹페이지·RSS 변경 감시를 관리합니다 (오너 전용).")

    @app_commands.command(name="추가", description="웹페이지 또는 RSS URL을 감시 목록에 추가합니다.")
    @app_commands.describe(이름="알림에 표시할 이름", url="감시할 공개 http/https URL")
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def add(self, interaction: discord.Interaction, 이름: str, url: str) -> None:
        if not _is_owner(interaction.user.id):
            await interaction.response.send_message("오너만 사용할 수 있습니다.", ephemeral=True)
            return
        if interaction.channel is None:
            await interaction.response.send_message("채널 정보를 확인할 수 없습니다.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        try:
            final_url, _ctype, raw_text = await safe_fetch_text(url)
            kind, digest, summary, _link = watch_store.compute_watch_snapshot(raw_text)
            async with watch_store.WATCH_LOCK:
                entry = watch_store.add_watch(
                    interaction.channel.id,
                    이름,
                    final_url,
                    kind=kind,
                    digest=digest,
                    summary=summary,
                )
        except ValueError as exc:
            await interaction.followup.send(f"❌ {exc}", ephemeral=True)
            return
        except Exception as exc:
            log.exception("웹 감시 등록 실패: url=%s", url)
            await interaction.followup.send("❌ 페이지를 불러오지 못했습니다.", ephemeral=True)
            await send_error_dm(interaction.user, "웹 감시 등록 오류", exc)
            return

        kind_label = "RSS" if entry["kind"] == "feed" else "웹페이지"
        await interaction.followup.send(
            f"🔔 **감시를 등록했습니다.**\n`{entry['id']}` {entry['name']} ({kind_label})",
            ephemeral=True,
        )

    @app_commands.command(name="목록", description="등록된 웹/RSS 감시 목록을 보여줍니다.")
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def list_items(self, interaction: discord.Interaction) -> None:
        if not _is_owner(interaction.user.id):
            await interaction.response.send_message("오너만 사용할 수 있습니다.", ephemeral=True)
            return

        items = watch_store.load_watches()
        if not items:
            await interaction.response.send_message("등록된 감시 항목이 없습니다.", ephemeral=True)
            return

        lines = ["🔔 **웹/RSS 감시 목록**"]
        for item in items:
            err = f" · 오류 {item['error_count']}" if item.get("error_count") else ""
            lines.append(f"- `{item['id']}` {item['name']} ({item.get('last_checked', '-')}{err})")
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="삭제", description="등록된 감시 항목을 ID로 삭제합니다.")
    @app_commands.describe(id="삭제할 감시 항목 ID (/감시 목록에서 확인)")
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def remove(self, interaction: discord.Interaction, id: str) -> None:
        if not _is_owner(interaction.user.id):
            await interaction.response.send_message("오너만 사용할 수 있습니다.", ephemeral=True)
            return

        async with watch_store.WATCH_LOCK:
            removed = watch_store.remove_watch(id)
        if removed is None:
            await interaction.response.send_message("해당 ID를 찾을 수 없습니다.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"🗑️ **감시를 삭제했습니다.**\n`{removed['id']}` {removed['name']}",
            ephemeral=True,
        )

    @app_commands.command(name="점검", description="등록된 감시 항목을 지금 즉시 1회 점검합니다.")
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def check_now(self, interaction: discord.Interaction) -> None:
        if not _is_owner(interaction.user.id):
            await interaction.response.send_message("오너만 사용할 수 있습니다.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        try:
            total, changed = await check_all_watches(interaction.client, notify=True)
        except Exception as exc:
            log.exception("웹 감시 수동 점검 실패")
            await interaction.followup.send("❌ 점검 중 오류가 발생했어요.", ephemeral=True)
            await send_error_dm(interaction.user, "웹 감시 점검 오류", exc)
            return
        await interaction.followup.send(
            f"🔔 **점검 완료 ({total}건)**\n변경 감지: {len(changed)}건",
            ephemeral=True,
        )


class SummaryCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="요약",
        description="최근 채널 대화나 붙여넣은 텍스트를 핵심만 요약합니다.",
    )
    @app_commands.describe(
        개수="요약할 최근 메시지 개수 (기본 30, 최대 100)",
        텍스트="직접 요약할 텍스트 (봇 미초대 서버에서도 사용 가능)",
    )
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def summarize(
        self,
        interaction: discord.Interaction,
        개수: app_commands.Range[int, 5, 100] = 30,
        텍스트: str = "",
    ) -> None:
        await interaction.response.defer(thinking=True)
        raw_text = (텍스트 or "").strip()

        if raw_text:
            transcript = raw_text
            header = "📝 **텍스트 요약**"
        else:
            channel = interaction.channel
            if channel is None or not hasattr(channel, "history"):
                await interaction.followup.send(
                    "이 서버 대화는 읽을 수 없어요.\n텍스트 옵션에 붙여넣어 주세요.",
                    ephemeral=True,
                )
                return
            bot_id = getattr(getattr(interaction.client, "user", None), "id", None)
            collected: list[str] = []
            try:
                async for msg in channel.history(limit=개수):
                    if bot_id is not None and getattr(msg.author, "id", None) == bot_id:
                        continue
                    content = (msg.clean_content or "").strip()
                    if not content:
                        continue
                    collected.append(f"{msg.author.display_name}: {content}")
            except discord.HTTPException:
                await interaction.followup.send(
                    "이 서버 대화는 읽을 수 없어요.\n텍스트 옵션에 붙여넣어 주세요.",
                    ephemeral=True,
                )
                return

            if not collected:
                await interaction.followup.send("요약할 대화가 없습니다.", ephemeral=True)
                return
            collected.reverse()
            transcript = "\n".join(collected)
            header = f"📝 **최근 대화 {len(collected)}개 요약**"

        channel_id = interaction.channel.id if interaction.channel else 0
        try:
            summary = await interaction.client.llm_service.summarize_text(transcript, channel_id=channel_id)
        except Exception as exc:
            log.exception("대화 요약 실패")
            await interaction.followup.send("❌ 요약 중 오류가 발생했어요.")
            await send_error_dm(interaction.user, "대화 요약 오류", exc)
            return

        rendered = truncate_for_discord(f"{header}\n{summary}")
        await interaction.followup.send(
            rendered,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        if channel_id and hasattr(interaction.client.llm_service, "record_command_turn"):
            await interaction.client.llm_service.record_command_turn(
                str(channel_id),
                f"[/요약] {header}",
                rendered,
            )


@app_commands.context_menu(name="요약하기")
@app_commands.allowed_installs(guilds=True, users=True)
@app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
async def summarize_message_context(interaction: discord.Interaction, message: discord.Message) -> None:
    content = (message.clean_content or "").strip()
    if not content:
        await interaction.response.send_message("요약할 텍스트가 없습니다.", ephemeral=True)
        return
    await interaction.response.defer(thinking=True, ephemeral=True)
    channel_id = interaction.channel.id if interaction.channel else 0
    try:
        summary = await interaction.client.llm_service.summarize_text(content, channel_id=channel_id)
    except Exception as exc:
        log.exception("메시지 컨텍스트 요약 실패")
        await interaction.followup.send("❌ 요약 중 오류가 발생했어요.", ephemeral=True)
        await send_error_dm(interaction.user, "메시지 요약 오류", exc)
        return
    await interaction.followup.send(
        truncate_for_discord(f"📝 **메시지 요약**\n{summary}"),
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(SummaryCog(bot))
