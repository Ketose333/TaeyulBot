import asyncio
import logging
from datetime import datetime

from discord.ext import commands, tasks

from app.utils.discord_reply import truncate_for_discord

log = logging.getLogger(__name__)


class ReminderScheduler(commands.Cog):

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.dispatch_due.start()

    def cog_unload(self) -> None:
        self.dispatch_due.cancel()

    @tasks.loop(seconds=30)
    async def dispatch_due(self) -> None:

    @dispatch_due.before_loop
    async def _wait_ready(self) -> None:
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReminderScheduler(bot))
