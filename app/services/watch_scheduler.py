"""등록된 웹페이지·RSS 감시 항목을 주기적으로 점검해 변경 시 Discord로 알린다."""
from __future__ import annotations

import logging
from urllib.parse import urljoin, urlparse

import discord
from discord.ext import commands, tasks

from app.utils import watch_store
from app.utils.discord_reply import truncate_for_discord
from app.utils.web_tools import safe_fetch_text

log = logging.getLogger(__name__)


def _sanitize_notification_link(raw_link: str, fallback_url: str) -> str:
    """외부 RSS 링크의 스킴·개행·구분자를 검증해 안전한 http/https URL만 반환한다."""
    candidate = urljoin(fallback_url, (raw_link or "").strip())
    if any(ch in candidate for ch in ("\r", "\n", " ", "<", ">")) or len(candidate) > 500:
        return fallback_url
    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return fallback_url
    return candidate


async def _resolve_channel(bot: commands.Bot, channel_id: int):
    channel = bot.get_channel(channel_id)
    if channel is not None:
        return channel
    try:
        return await bot.fetch_channel(channel_id)
    except Exception:
        return None


async def check_all_watches(
    bot: commands.Bot,
    *,
    notify: bool = True,
    path: str | None = None,
) -> tuple[int, list[dict]]:
    """모든 감시 항목을 1회 점검하고 (점검 수, 변경된 항목 리스트)를 반환한다."""
    async with watch_store.WATCH_LOCK:
        items = watch_store.load_watches(path)
        changed_entries: list[dict] = []

        for item in items:
            watch_id = item["id"]
            url = item["url"]
            try:
                final_url, _ctype, raw_text = await safe_fetch_text(url)
                kind, digest, summary, item_link = watch_store.compute_watch_snapshot(raw_text)
            except Exception as exc:
                log.warning("웹 감시 점검 실패: id=%s (%s)", watch_id, type(exc).__name__)
                watch_store.update_watch_state(watch_id, error=True, path=path)
                continue

            prev_digest = item.get("last_digest", "")
            clean_summary = " ".join((summary or "").split())[:120]
            watch_store.update_watch_state(watch_id, digest=digest, summary=clean_summary, error=False, path=path)

            if prev_digest and digest != prev_digest:
                target_link = _sanitize_notification_link(item_link, final_url)
                change = {
                    "id": watch_id,
                    "name": item["name"],
                    "channel_id": item["channel_id"],
                    "kind": kind,
                    "summary": clean_summary,
                    "link": target_link,
                }
                changed_entries.append(change)
                if notify:
                    channel = await _resolve_channel(bot, item["channel_id"])
                    if channel is not None and hasattr(channel, "send"):
                        lines = [f"🔔 **[{item['name']}] 변경 감지**"]
                        if clean_summary:
                            lines.append(clean_summary)
                        if target_link:
                            lines.append(f"<{target_link}>")
                        try:
                            await channel.send(
                                truncate_for_discord("\n".join(lines)),
                                allowed_mentions=discord.AllowedMentions.none(),
                            )
                        except discord.HTTPException:
                            log.warning("웹 감시 알림 전송 실패: id=%s channel=%s", watch_id, item["channel_id"])

        return len(items), changed_entries


class WatchSchedulerCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._check_watches_loop.start()

    async def cog_unload(self) -> None:
        self._check_watches_loop.cancel()

    @tasks.loop(minutes=30)
    async def _check_watches_loop(self) -> None:
        try:
            await check_all_watches(self.bot, notify=True)
        except Exception:
            log.exception("웹 감시 스케줄러 루프 오류")

    @_check_watches_loop.before_loop
    async def _before_loop(self) -> None:
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(WatchSchedulerCog(bot))
