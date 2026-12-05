"""PC 실행기 명령 실행 전 오너 승인 버튼."""
import asyncio

import discord

APPROVAL_TIMEOUT = 120


class ApprovalView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=APPROVAL_TIMEOUT)
        self.owner_id = owner_id
        self.decision: asyncio.Future = asyncio.get_running_loop().create_future()
        self.timed_out = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("오너만 승인할 수 있어요.", ephemeral=True)
            return False
        return True

    async def _finish(self, interaction: discord.Interaction, approved: bool) -> None:
        if not self.decision.done():
            self.decision.set_result(approved)
        for child in self.children:
            child.disabled = True
        text = "✅ 승인됨" if approved else "❌ 거절됨"

    @discord.ui.button(label="실행 승인", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self._finish(interaction, True)

    @discord.ui.button(label="거절", style=discord.ButtonStyle.danger)
    async def deny(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self._finish(interaction, False)

    async def on_timeout(self) -> None:
        self.timed_out = True
        if not self.decision.done():
            self.decision.set_result(False)


    async def approver(label: str) -> bool:
        view = ApprovalView(owner_id)
        message = await channel.send(
            view=view,
        )
        approved = await view.decision
        if view.timed_out:
            for child in view.children:
                child.disabled = True
            try:
                await message.edit(content=f"{message.content}\n⌛ 시간 초과로 취소", view=view)
            except discord.HTTPException:
                pass
        return approved

    return approver
