"""알림 대상 채널을 이름·ID·멘션으로 찾는다(오너 전용 알림 도구에서 사용)."""
import re

import discord

_MENTION = re.compile(r"^<#(\d+)>$")


def normalize_channel_name(name: str) -> str:
    """이모지·구분 기호(┃, -, _ 등)를 빼고 소문자 영문·숫자·한글만 남긴다."""
    return "".join(ch for ch in (name or "").lower() if ch.isalnum())


def _sendable(channel, bot_user=None) -> bool:
    """봇이 보낼 수 있는 텍스트 채널·활성 스레드인지. 권한을 확인할 수 없으면 거부한다."""
    if not isinstance(channel, (discord.TextChannel, discord.Thread)):
        return False
    if isinstance(channel, discord.Thread) and (channel.archived or channel.locked):
        return False
    me = channel.guild.me
    if me is None:
        return False
    perms = channel.permissions_for(me)
    return perms.send_messages_in_threads if isinstance(channel, discord.Thread) else perms.send_messages


def pick_channel(channels: list, text: str):
    """정확한 이름 → 정규화 일치 → 정규화 포함 순으로 찾는다. (채널, None) 또는 (None, 오류|None)."""
    key = normalize_channel_name(text)
    for matcher in (lambda c: c.name == text,
                    lambda c: bool(key) and normalize_channel_name(c.name) == key,
                    lambda c: bool(key) and key in normalize_channel_name(c.name)):
        found = [c for c in channels if matcher(c)]
        if len(found) == 1:
            return found[0], None
        if len(found) > 1:
            names = ", ".join(f"#{c.name}({c.guild.name})" for c in found[:5])
            return None, f"이름이 겹치는 채널이 여러 개입니다: {names}. 채널을 멘션하거나 ID로 알려 주세요."
    return None, None


def make_channel_resolver(bot: discord.Client):
    """resolve(query, origin_channel_id) -> (channel_id, '#이름') 또는 (None, 오류 문구).
    요청이 온 서버를 먼저 찾고, 없으면 봇이 들어가 있는 다른 서버에서 찾는다."""

    def resolve(query: str, origin_channel_id: int):
        raw = (query or "").strip()
        text = raw.lstrip("#").strip()
        if not text:
            return None, "채널 이름이 비어 있습니다."
        m = _MENTION.match(raw)
        if m or text.isdigit():
            channel = bot.get_channel(int(m.group(1) if m else text))
            if channel is None or not _sendable(channel, bot.user):
                return None, "그 채널을 찾지 못했거나 메시지를 보낼 권한이 없습니다."
            return channel.id, f"#{channel.name}"

        origin_guild = getattr(bot.get_channel(origin_channel_id), "guild", None)
        scopes = ([[origin_guild]] if origin_guild else []) + [list(bot.guilds)]
        for guilds in scopes:
            channels = [c for g in guilds for c in list(g.text_channels) + list(g.threads)
                        if _sendable(c, bot.user)]
            channel, error = pick_channel(channels, text)
            if channel:
                return channel.id, f"#{channel.name}"
            if error:
                return None, error
        return None, f"'{text}' 채널을 찾지 못했습니다."

    return resolve
