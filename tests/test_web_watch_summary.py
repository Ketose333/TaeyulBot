"""웹 검색·URL SSRF 방어·RSS/웹 감시·/요약·우클릭 요약하기 테스트."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord
import pytest

from app.commands.web_tools_cmd import SummaryCog, WatchGroup, summarize_message_context
from app.services.watch_scheduler import check_all_watches
from app.utils import watch_store
from app.utils.web_tools import (
    extract_feed_latest,
    extract_readable_text,
    validate_public_url,
)


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/a",
        "http://user:pass@example.com/",
        "http://localhost:8765/runner",
        "http://127.0.0.1:8765/runner",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/admin",
        "http://192.168.1.1/",
        "http://[::1]:8080/",
        "http://service.internal/secret",
    ],
)
def test_validate_public_url_blocks_ssrf_targets(bad_url):
    with pytest.raises(ValueError):
        validate_public_url(bad_url)


def test_validate_public_url_allows_public_ip(monkeypatch):
    monkeypatch.setattr(
        "app.utils.web_tools.socket.getaddrinfo",
        lambda host, port, type=0: [(2, 1, 6, "", ("93.184.216.34", port))],
    )
    assert validate_public_url("https://example.com/news") == "https://example.com/news"


def test_extract_readable_text_and_feed_latest():
    html = "<html><head><title>테스트 제목</title><style>body{}</style></head><body><script>bad()</script><p>안녕   세상</p></body></html>"
    title, body = extract_readable_text(html)
    assert title == "테스트 제목"
    assert body == "안녕 세상"

    rss = """<?xml version="1.0"?><rss version="2.0"><channel><item><title>새 공지</title><link>https://example.com/1</link></item></channel></rss>"""
    assert extract_feed_latest(rss) == ("새 공지", "https://example.com/1")

    atom = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>v2.0</title><link href="https://example.com/v2"/></entry></feed>"""
    assert extract_feed_latest(atom) == ("v2.0", "https://example.com/v2")

    # DTD / ENTITY 선언이 있는 XML은 차단
    xxe = '<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY xxe "boom">]><rss><channel><item><title>&xxe;</title></item></channel></rss>'
    assert extract_feed_latest(xxe) is None


def test_ssrf_blocks_multicast_non_standard_port_and_pins_ip():
    from app.utils.web_tools import _build_pinned_request

    for bad in ("http://224.0.0.1/", "https://example.com:8443/"):
        with pytest.raises(ValueError):
            validate_public_url(bad)

    pinned_url, headers, extensions = _build_pinned_request("https://example.com/a?b=1", "93.184.216.34", "example.com", 443)
    assert pinned_url == "https://93.184.216.34/a?b=1"
    assert headers == {"Host": "example.com"}
    assert extensions == {"sni_hostname": b"example.com"}


def test_watch_scheduler_sanitizes_malicious_feed_links():
    from app.services.watch_scheduler import _sanitize_notification_link

    assert _sanitize_notification_link("javascript:alert(1)", "https://a.com/rss") == "https://a.com/rss"
    assert _sanitize_notification_link("https://evil.com>\n[click](https://evil.com)", "https://a.com/rss") == "https://a.com/rss"
    assert _sanitize_notification_link("/post/2", "https://a.com/rss") == "https://a.com/post/2"


@pytest.mark.asyncio
async def test_watch_scheduler_notifies_only_when_content_changes(tmp_path):
    watch_path = str(tmp_path / "watches.json")
    kind, d1, s1, _ = watch_store.compute_watch_snapshot("<rss><channel><item><title>1번</title><link>https://a.com/1</link></item></channel></rss>")
    entry = watch_store.add_watch(555, "공지", "https://a.com/rss", kind=kind, digest=d1, summary=s1, path=watch_path)

    channel = SimpleNamespace(send=AsyncMock())
    bot = SimpleNamespace(get_channel=lambda cid: channel if cid == 555 else None)

    # 동일 내용 → 알림 없음
    with patch(
        "app.services.watch_scheduler.safe_fetch_text",
        AsyncMock(return_value=("https://a.com/rss", "application/xml", "<rss><channel><item><title>1번</title><link>https://a.com/1</link></item></channel></rss>")),
    ):
        total, changed = await check_all_watches(bot, notify=True, path=watch_path)
    assert total == 1 and changed == []
    channel.send.assert_not_awaited()

    # 새 항목 등장 → 알림 전송
    with patch(
        "app.services.watch_scheduler.safe_fetch_text",
        AsyncMock(return_value=("https://a.com/rss", "application/xml", "<rss><channel><item><title>2번</title><link>https://a.com/2</link></item></channel></rss>")),
    ):
        total, changed = await check_all_watches(bot, notify=True, path=watch_path)
    assert total == 1 and len(changed) == 1
    assert changed[0]["id"] == entry["id"]
    channel.send.assert_awaited_once()
    sent = channel.send.await_args.args[0]
    assert "[공지] 변경 감지" in sent
    assert "2번" in sent


@pytest.mark.asyncio
async def test_watch_group_is_owner_only(monkeypatch):
    monkeypatch.setenv("OWNER_DISCORD_ID", "42")
    group = WatchGroup()
    guest = SimpleNamespace(
        user=SimpleNamespace(id=7),
        channel=SimpleNamespace(id=100),
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await group.list_items.callback(group, guest)
    assert "오너만" in guest.response.send_message.await_args.args[0]


@pytest.mark.asyncio
async def test_summary_command_handles_direct_text_and_uninvited_server():
    cog = SummaryCog(MagicMock())

    # 1. 직접 텍스트 입력 (봇 미초대 타 서버에서도 동작)
    llm_service = SimpleNamespace(summarize_text=AsyncMock(return_value="- 핵심 1\n- 핵심 2"))
    interaction = SimpleNamespace(
        channel=SimpleNamespace(id=100),
        user=SimpleNamespace(id=1),
        client=SimpleNamespace(user=SimpleNamespace(id=999), llm_service=llm_service),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    await cog.summarize.callback(cog, interaction, 개수=30, 텍스트="긴 회의 내용입니다.")
    llm_service.summarize_text.assert_awaited_once()
    assert "텍스트 요약" in interaction.followup.send.await_args.args[0]

    # 2. 봇 미초대 서버에서 history 접근 Forbidden 시 친절한 안내
    async def forbidden_history(limit=30):
        raise discord.Forbidden(MagicMock(status=403, reason="Forbidden"), "Missing Access")
        yield  # pragma: no cover

    blocked_interaction = SimpleNamespace(
        channel=SimpleNamespace(id=100, history=forbidden_history),
        user=SimpleNamespace(id=1),
        client=SimpleNamespace(user=SimpleNamespace(id=999), llm_service=llm_service),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    await cog.summarize.callback(cog, blocked_interaction, 개수=20, 텍스트="")
    msg = blocked_interaction.followup.send.await_args.args[0]
    assert "텍스트 옵션에 붙여넣어 주세요" in msg


@pytest.mark.asyncio
async def test_summarize_message_context_menu_works():
    llm_service = SimpleNamespace(summarize_text=AsyncMock(return_value="- 핵심 요약"))
    interaction = SimpleNamespace(
        channel=SimpleNamespace(id=100),
        user=SimpleNamespace(id=1),
        client=SimpleNamespace(llm_service=llm_service),
        response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    target_msg = SimpleNamespace(clean_content="아주 긴 공지사항 본문입니다.")
    await summarize_message_context.callback(interaction, target_msg)
    llm_service.summarize_text.assert_awaited_once()
    assert "메시지 요약" in interaction.followup.send.await_args.args[0]
