"""Suno Custom Mode 프리셋·생성·69어절 검증·편곡 길이 명령 그룹(/수노)."""
from __future__ import annotations

import logging

import discord
from discord import app_commands

from app.utils.discord_reply import truncate_for_discord
from app.utils.error_dm import send_error_dm
from app.utils.suno_engine import (
    apply_bpm_override,
    build_suno_llm_prompts,
    compute_arrangement,
    get_baseline,
    load_baselines,
    parse_suno_llm_response,
    validate_rhythm_game_styles,
)

log = logging.getLogger(__name__)


def _family_choices() -> list[app_commands.Choice[str]]:
    return [
        app_commands.Choice(name=item["label"], value=item["family"])
        for item in load_baselines()
    ]


class SunoGroup(app_commands.Group):
    def __init__(self) -> None:
        super().__init__(name="수노", description="Suno 프리셋·프롬프트 생성·69어절 검증·편곡 길이를 제공합니다.")

    @app_commands.command(name="프리셋", description="10계열 리듬게임 Canonical Baseline Styles를 불러옵니다.")
    @app_commands.describe(
        장르="불러올 Baseline 장르",
        bpm="선택: BPM만 변경 (미입력 시 원문 유지)",
    )
    @app_commands.choices(장르=_family_choices())
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def preset(
        self,
        interaction: discord.Interaction,
        장르: str,
        bpm: app_commands.Range[int, 60, 300] | None = None,
    ) -> None:
        base = get_baseline(장르)
        if base is None:
            await interaction.response.send_message("❌ 장르를 찾을 수 없어요.", ephemeral=True)
            return

        effective_bpm = bpm or int(base["default_bpm"])
        styles = apply_bpm_override(base["styles"], bpm)
        arr = compute_arrangement(effective_bpm, bars=96, beats_per_bar=4)
        msg = (
            f"🎵 **{base['label']}**\n"
            f"BPM {effective_bpm} · 96마디 ≈ {arr['duration_text']}\n"
            f"```\n{styles}\n```"
        )
        await interaction.response.send_message(
            truncate_for_discord(msg),
            allowed_mentions=discord.AllowedMentions.none(),
        )
        llm_service = getattr(getattr(interaction, "client", None), "llm_service", None)
        channel = getattr(interaction, "channel", None)
        if llm_service is not None and channel is not None and hasattr(llm_service, "record_command_turn"):
            await llm_service.record_command_turn(
                str(channel.id),
                f"[/수노 프리셋] {base['label']} (BPM {effective_bpm})",
                msg,
            )

    @app_commands.command(name="생성", description="설명에 맞는 Suno Styles·Exclude·Lyrics를 생성합니다.")
    @app_commands.describe(
        설명="원하는 분위기·장르·악기 구성",
        보컬="보컬 가사 포함 여부 (기본 False: inst)",
        bpm="선택: 목표 BPM",
        참고장르="선택: 참고할 리듬게임 Baseline",
    )
    @app_commands.choices(참고장르=_family_choices())
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def generate(
        self,
        interaction: discord.Interaction,
        설명: str,
        보컬: bool = False,
        bpm: app_commands.Range[int, 60, 300] | None = None,
        참고장르: str = "",
    ) -> None:
        cleaned = (설명 or "").strip()
        if not cleaned:
            await interaction.response.send_message("❌ 설명을 입력해 주세요.", ephemeral=True)
            return

        await interaction.response.defer(thinking=True)
        channel_id = interaction.channel.id if interaction.channel else 0
        sys_p, user_p = build_suno_llm_prompts(
            cleaned,
            vocal=보컬,
            bpm=bpm,
            ref_family=참고장르 or None,
        )
        try:
            raw = await interaction.client.llm_service.complete_oneshot(
                sys_p,
                user_p,
                channel_id=channel_id,
                temperature=0.6,
                label="Suno 생성",
            )
        except Exception as exc:
            log.exception("Suno 프롬프트 생성 실패")
            await interaction.followup.send("❌ 프롬프트 생성에 실패했어요.")
            await send_error_dm(interaction.user, "Suno 생성 오류", exc)
            return

        result = parse_suno_llm_response(raw, vocal=보컬)
        parts = [f"🎵 **Suno ({'보컬' if 보컬 else 'inst'})**", f"**Styles**\n```\n{result['styles']}\n```"]
        if result["exclude"]:
            parts.append(f"**Exclude**\n```\n{result['exclude']}\n```")
        if 보컬 and result["lyrics"]:
            parts.append(f"**Lyrics**\n```\n{result['lyrics']}\n```")

        rendered = truncate_for_discord("\n".join(parts))
        await interaction.followup.send(
            rendered,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        if channel_id and hasattr(interaction.client.llm_service, "record_command_turn"):
            await interaction.client.llm_service.record_command_turn(
                str(channel_id),
                f"[/수노 생성] {cleaned}",
                rendered,
            )

    @app_commands.command(name="검증", description="리듬게임 69어절 Baseline 가드레일 위반 여부를 검사합니다.")
    @app_commands.describe(
        styles="검사할 Suno Styles 원문",
        장르="선택: 특정 장르 고정 어절까지 검사",
    )
    @app_commands.choices(장르=_family_choices())
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def validate(
        self,
        interaction: discord.Interaction,
        styles: str,
        장르: str = "",
    ) -> None:
        issues = validate_rhythm_game_styles(styles, family=장르 or None)
        if not issues:
            await interaction.response.send_message("✅ 69어절 규격을 통과했어요.", ephemeral=True)
            return

        body = "\n".join(f"- {item}" for item in issues[:10])
        more = f"\n… 외 {len(issues) - 10}건" if len(issues) > 10 else ""
        await interaction.response.send_message(
            truncate_for_discord(f"❌ **규격 위반 ({len(issues)}건)**\n{body}{more}"),
            ephemeral=True,
        )

    @app_commands.command(name="길이", description="BPM과 마디 수로 곡 길이와 8섹션 편곡표를 계산합니다.")
    @app_commands.describe(
        bpm="BPM (기본 174)",
        마디="총 마디 수 (기본 96)",
        박자="마디당 박자 수 (기본 4)",
    )
    @app_commands.allowed_installs(guilds=True, users=True)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def arrangement_length(
        self,
        interaction: discord.Interaction,
        bpm: app_commands.Range[int, 40, 320] = 174,
        마디: app_commands.Range[int, 8, 512] = 96,
        박자: app_commands.Range[int, 2, 12] = 4,
    ) -> None:
        arr = compute_arrangement(bpm, bars=마디, beats_per_bar=박자)
        rows = [f"{s:>3}-{e:<3}  {name}" for name, s, e in arr["sections"]]
        msg = (
            f"⏱️ **{bpm} BPM · {마디}마디 ({박자}/4)**\n"
            f"길이: `{arr['duration_text']}` (8마디 `{arr['eight_bar_seconds']:.2f}s`)\n"
            f"```\n" + "\n".join(rows) + "\n```"
        )
        await interaction.response.send_message(
            truncate_for_discord(msg),
            allowed_mentions=discord.AllowedMentions.none(),
        )
