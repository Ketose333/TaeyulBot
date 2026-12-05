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
        # 화면 갱신이 실패해도 결정은 바로 전달한다.
        if not self.decision.done():
            self.decision.set_result(approved)
        for child in self.children:
            child.disabled = True
        text = "✅ 승인됨" if approved else "❌ 거절됨"
        try:
            await interaction.response.edit_message(content=f"{interaction.message.content}\n{text}", view=self)
        finally:
            self.stop()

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


def _one_line(text: str, limit: int) -> str:
    """줄바꿈·백틱을 없애 한 줄 코드 표기 안에 가둔다(승인 문구 위조 방지)."""
    text = " ".join((text or "").split()).replace("`", "'")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def build_approval_text(label: str, trigger: str) -> str:
    return (
        f"🖥️ PC에서 `{_one_line(label, 200)}` 실행을 요청했어.\n"
        f"요청 메시지: `{_one_line(trigger, 120) or '(없음)'}`\n"
        f"이 요청이 맞을 때만 승인해 줘. {APPROVAL_TIMEOUT // 60}분 안에 승인하지 않으면 취소돼."
    )


def make_discord_approver(channel: discord.abc.Messageable, owner_id: int, trigger: str = ""):
    """trigger: 이 실행을 부른 오너 메시지. 승인 창에 함께 보여 줘 주입된 요청을 습관적으로 승인하지 않게 한다."""

    async def approver(label: str) -> bool:
        view = ApprovalView(owner_id)
        message = await channel.send(
            build_approval_text(label, trigger),
            view=view,
            allowed_mentions=discord.AllowedMentions.none(),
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
