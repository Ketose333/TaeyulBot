import asyncio
import logging
from datetime import datetime

import discord
from discord.ext import commands, tasks

from app.utils.discord_reply import truncate_for_discord
from app.utils.reminder_store import KST, PERMANENT, SENT, TRANSIENT, collect_due, finish_due

log = logging.getLogger(__name__)


class ReminderScheduler(commands.Cog):
    """data/reminders.json을 30초마다 확인해 시각이 된 알림을 등록 채널로 보낸다.
    발송에 성공한 뒤에만 저장소에서 지우거나 다음 시각으로 옮긴다(실패 시 재시도)."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.dispatch_due.start()

    def cog_unload(self) -> None:
        self.dispatch_due.cancel()

    async def _send(self, item: dict) -> str:
        try:
            channel = self.bot.get_channel(item["channel_id"]) or await self.bot.fetch_channel(item["channel_id"])
            text = item["message"] if item.get("plain") else f"⏰ 알림: {item['message']}"
            await channel.send(
                truncate_for_discord(text),
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return SENT
        except (discord.NotFound, discord.Forbidden):
            log.warning("알림 채널에 보낼 수 없음(삭제·권한 없음): id=%s channel=%s", item.get("id"), item.get("channel_id"))
            return PERMANENT
        except Exception:
            log.exception("알림 발송 일시 실패, 재시도 예정: id=%s channel=%s", item.get("id"), item.get("channel_id"))
            return TRANSIENT

    @tasks.loop(seconds=30)
    async def dispatch_due(self) -> None:
        # 어떤 예외도 루프를 멈추지 않게 한다(tasks.loop는 네트워크 계열 외 예외에서 정지).
        try:
            now = datetime.now(KST)
            for item in await asyncio.to_thread(collect_due, now):
                outcome = await self._send(item)
                try:
                    await asyncio.to_thread(finish_due, item["id"], now, outcome)
                except Exception:
                    log.exception("알림 결과 저장 실패: id=%s", item.get("id"))
        except Exception:
            log.exception("알림 루프 처리 중 오류")

    @dispatch_due.before_loop
    async def _wait_ready(self) -> None:
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReminderScheduler(bot))
