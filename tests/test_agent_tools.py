from datetime import datetime, timedelta

import pytest

from app.utils import memory_tool, reminder_store, skill_loader
from app.utils.reminder_store import KST

NOW = datetime(2026, 12, 5, 22, 0, tzinfo=KST)


# --- 런타임 기억 ---------------------------------------------------------------

def test_memory_add_list_remove(tmp_path):
    path = str(tmp_path / "memory" / "MEMORY.md")
    assert memory_tool.read_runtime_memory(path) == ""
    assert memory_tool.add_memory("오너는 짧은 보고를 원한다.", NOW, path) == "기억했습니다."
    assert memory_tool.add_memory("오너는   짧은 보고를 원한다.", NOW, path) == "이미 같은 기억이 있습니다."
    memory_tool.add_memory("배포는 저녁에 한다.", NOW, path)

    block = memory_tool.read_runtime_memory(path)
    assert "1. [2026-12-05] 오너는 짧은 보고를 원한다." in block
    assert "2. [2026-12-05] 배포는 저녁에 한다." in block

    assert memory_tool.remove_memory(1, path).startswith("삭제했습니다")
    assert "1. [2026-12-05] 배포는 저녁에 한다." in memory_tool.read_runtime_memory(path)
    assert "없습니다" in memory_tool.remove_memory(5, path)


def test_memory_rejects_empty_and_long(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    assert "비어" in memory_tool.add_memory("   ", NOW, path)
    assert "이하" in memory_tool.add_memory("가" * (memory_tool.MAX_NOTE_CHARS + 1), NOW, path)


def test_memory_keeps_only_latest_entries(tmp_path, monkeypatch):
    path = str(tmp_path / "MEMORY.md")
    monkeypatch.setattr(memory_tool, "MAX_ENTRIES", 2)
    for note in ("a", "b", "c"):
        memory_tool.add_memory(note, NOW, path)
    block = memory_tool.read_runtime_memory(path)
    assert "] a" not in block and "] b" in block and "] c" in block


# --- 알림 -------------------------------------------------------------------

@pytest.mark.parametrize("when, expected_due, daily", [
    ("+30m", NOW + timedelta(minutes=30), ""),
    ("+2h", NOW + timedelta(hours=2), ""),
    ("+1d", NOW + timedelta(days=1), ""),
    ("23:30", NOW.replace(hour=23, minute=30), "23:30"),
    ("08:00", (NOW + timedelta(days=1)).replace(hour=8, minute=0), "08:00"),
    ("2026-12-24 09:00", datetime(2026, 12, 24, 9, 0, tzinfo=KST), "09:00"),
])
def test_parse_when(when, expected_due, daily):
    assert reminder_store.parse_when(when, NOW) == (expected_due, daily)


@pytest.mark.parametrize("when", ["내일", "25:00", "2026-12-01 09:00", ""])
def test_parse_when_rejects_invalid(when):
    with pytest.raises(ValueError):
        reminder_store.parse_when(when, NOW)


def test_reminder_once_and_daily_dispatch(tmp_path):
    path = str(tmp_path / "reminders.json")
    assert "등록" in reminder_store.add_reminder(1, "물 마시기", "+30m", now=NOW, path=path)
    assert "등록" in reminder_store.add_reminder(1, "브리핑", "23:00", repeat_daily=True, now=NOW, path=path)
    assert "HH:MM" in reminder_store.add_reminder(1, "x", "+5m", repeat_daily=True, now=NOW, path=path)

    assert reminder_store.pop_due(NOW + timedelta(minutes=10), path) == []
    due = reminder_store.pop_due(NOW + timedelta(minutes=31), path)
    assert [d["message"] for d in due] == ["물 마시기"]

    # 매일 알림: 봇이 이틀 꺼져 있었어도 한 번만 보내고 다음 날 같은 시각으로 옮긴다
    later = NOW + timedelta(days=2, hours=2)
    due = reminder_store.pop_due(later, path)
    assert [d["message"] for d in due] == ["브리핑"]
    listed = reminder_store.list_reminders_text(1, path)
    assert "매일 23:00 — 브리핑" in listed and "물 마시기" not in listed
    assert reminder_store.pop_due(later, path) == []


def test_reminder_cancel_and_scope(tmp_path):
    path = str(tmp_path / "reminders.json")
    msg = reminder_store.add_reminder(7, "A", "+1h", now=NOW, path=path)
    rid = msg.split("[", 1)[1].split("]", 1)[0]
    assert reminder_store.list_reminders_text(8, path) == "등록된 알림이 없습니다."
    assert "취소" in reminder_store.remove_reminder(rid, path)
    assert "찾지 못했습니다" in reminder_store.remove_reminder(rid, path)


def test_reminder_limits(tmp_path, monkeypatch):
    path = str(tmp_path / "reminders.json")
    monkeypatch.setattr(reminder_store, "MAX_REMINDERS", 1)
    reminder_store.add_reminder(1, "A", "+1h", now=NOW, path=path)
    assert "최대" in reminder_store.add_reminder(1, "B", "+1h", now=NOW, path=path)
    assert "이하" in reminder_store.add_reminder(1, "x" * 501, "+1h", now=NOW, path=path)


# --- 스킬 -------------------------------------------------------------------

def _skill(root, folder, text):
    d = root / folder
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(text, encoding="utf-8")


def test_discover_skills_filters_by_owner_and_format(tmp_path):
    _skill(tmp_path, "owner-skill", "---\nname: owner-skill\ndescription: 오너용\n---\n본문 A")
    _skill(tmp_path, "public-skill", "---\nname: public-skill\ndescription: 공개\nowner_only: false\n---\n본문 B")
    _skill(tmp_path, "mismatch", "---\nname: other\ndescription: 이름 불일치\n---\n")
    _skill(tmp_path, "no-front", "본문만 있음")
    _skill(tmp_path, "Bad_Name", "---\nname: Bad_Name\ndescription: x\n---\n")

    assert set(skill_loader.discover_skills(True, str(tmp_path))) == {"owner-skill", "public-skill"}
    assert set(skill_loader.discover_skills(False, str(tmp_path))) == {"public-skill"}


def test_skill_index_and_loader(tmp_path):
    _skill(tmp_path, "demo", "---\nname: demo\ndescription: 데모 설명\n---\n지침 본문")
    skills = skill_loader.discover_skills(True, str(tmp_path))
    assert "- demo: 데모 설명" in skill_loader.build_skill_index(skills)
    load_skill = skill_loader.make_skill_tool(skills)
    assert load_skill.invoke({"name": "demo"}) == "지침 본문"
    assert "없는 스킬" in load_skill.invoke({"name": "nope"})


def test_repository_skills_are_valid():
    skills = skill_loader.discover_skills(True)
    assert {"memory-hygiene", "daily-briefing"} <= set(skills)
    assert skill_loader.discover_skills(False) == {}


def test_reminder_permanent_failure_drops_after_cap(tmp_path, monkeypatch):
    path = str(tmp_path / "reminders.json")
    monkeypatch.setattr(reminder_store, "MAX_SEND_FAILURES", 2)
    reminder_store.add_reminder(1, "A", "+1m", now=NOW, path=path)
    later = NOW + timedelta(minutes=2)
    rid = reminder_store.collect_due(later, path)[0]["id"]
    reminder_store.finish_due(rid, later, reminder_store.PERMANENT, path)
    assert len(reminder_store.collect_due(later, path)) == 1   # 1회: 재시도 대기
    reminder_store.finish_due(rid, later, reminder_store.PERMANENT, path)
    assert reminder_store.collect_due(later, path) == []       # 한도 도달: 삭제


def test_reminder_transient_failure_keeps_retrying_within_window(tmp_path):
    path = str(tmp_path / "reminders.json")
    reminder_store.add_reminder(1, "once", "+1m", now=NOW, path=path)
    reminder_store.add_reminder(1, "daily", "22:05", repeat_daily=True, now=NOW, path=path)
    soon = NOW + timedelta(minutes=10)
    for item in reminder_store.collect_due(soon, path):
        for _ in range(10):  # 장애가 몇 분 이어져도 지우지 않는다
            reminder_store.finish_due(item["id"], soon, reminder_store.TRANSIENT, path)
    assert {i["message"] for i in reminder_store.collect_due(soon, path)} == {"once", "daily"}

    # 창을 넘기면: 1회 알림은 포기, 매일 알림은 다음 날로 이동(삭제하지 않음)
    late = NOW + timedelta(hours=25)
    for item in reminder_store.collect_due(late, path):
        reminder_store.finish_due(item["id"], late, reminder_store.TRANSIENT, path)
    listed = reminder_store.list_reminders_text(1, path)
    assert "once" not in listed and "매일 22:05 — daily" in listed
    assert reminder_store.collect_due(late, path) == []


def test_reminder_skips_malformed_items(tmp_path):
    path = tmp_path / "reminders.json"
    path.write_text('{"items": [{"id": "x"}, {"id": "y", "due_at": "bad"}]}', encoding="utf-8")
    assert reminder_store.collect_due(NOW, str(path)) == []


def test_reminder_relative_limit():
    with pytest.raises(ValueError):
        reminder_store.parse_when("+99999999999d", NOW)


# --- 다른 채널 지정·그대로 말하기 (#20) --------------------------------------------

def test_schedule_to_other_channel_plain(tmp_path, monkeypatch):
    path = str(tmp_path / "reminders.json")
    monkeypatch.setattr(reminder_store, "REMINDERS_PATH", path)
    resolver = lambda q, origin: (555, "#🤩십덕") if "십덕" in q else (None, "없음")
    schedule, list_tool, _ = reminder_store.make_reminder_tools(100, resolver)
    out = schedule.invoke({"message": "안녕", "when": "+1m", "channel": "🤩십덕", "say_as_is": True})
    assert "#🤩십덕" in out and "등록" in out
    item = reminder_store.collect_due(datetime.now(KST) + timedelta(minutes=2), path)[0]
    assert item["channel_id"] == 555 and item["plain"] is True and item["origin_channel_id"] == 100
    assert "안녕" in list_tool.invoke({})                       # 등록한 채널에서도 보인다
    assert schedule.invoke({"message": "x", "when": "+1m", "channel": "없는방"}) == "없음"


def test_schedule_other_channel_without_resolver(tmp_path, monkeypatch):
    monkeypatch.setattr(reminder_store, "REMINDERS_PATH", str(tmp_path / "r.json"))
    schedule = reminder_store.make_reminder_tools(100)[0]
    assert "사용할 수 없습니다" in schedule.invoke({"message": "x", "when": "+1m", "channel": "a"})


def test_pick_channel_normalizes_emoji_and_separators():
    from types import SimpleNamespace
    from app.utils.channel_resolver import pick_channel
    g = SimpleNamespace(name="서버")
    chans = [SimpleNamespace(name=n, guild=g) for n in ("🤩┃십덕", "일반", "십덕-잡담")]
    assert pick_channel(chans, "🤩십덕")[0].name == "🤩┃십덕"      # 정규화 일치가 포함보다 우선
    assert pick_channel(chans, "일반")[0].name == "일반"
    none, err = pick_channel(chans, "덕")
    assert none is None and "여러 개" in err
    assert pick_channel(chans, "없음") == (None, None)


@pytest.mark.asyncio
async def test_scheduler_sends_plain_without_prefix():
    from unittest.mock import AsyncMock, MagicMock
    from app.services.reminder_scheduler import ReminderScheduler
    channel = MagicMock(); channel.send = AsyncMock()
    bot = MagicMock(); bot.get_channel.return_value = channel
    cog = ReminderScheduler.__new__(ReminderScheduler); cog.bot = bot
    assert await cog._send({"id": "a", "channel_id": 1, "message": "안녕", "plain": True}) == reminder_store.SENT
    assert channel.send.call_args.args[0] == "안녕"
    await cog._send({"id": "b", "channel_id": 1, "message": "물"})
    assert channel.send.call_args.args[0] == "⏰ 알림: 물"


def test_remember_doc_requires_explicit_requests():
    assert "반드시 기록" in memory_tool.remember.description


# --- channel_resolver (#20 리뷰 보강) ---------------------------------------------

def _fake_discord_env(monkeypatch):
    import discord
    from types import SimpleNamespace
    from app.utils import channel_resolver

    class FakeText:
        def __init__(self, cid, name, guild, can_send=True):
            self.id, self.name, self.guild, self._can = cid, name, guild, can_send

        def permissions_for(self, _me):
            return SimpleNamespace(send_messages=self._can, send_messages_in_threads=self._can)

    class FakeThread(FakeText):
        archived = False
        locked = False

    monkeypatch.setattr(discord, "TextChannel", FakeText)
    monkeypatch.setattr(discord, "Thread", FakeThread)
    home = SimpleNamespace(name="홈", me=object(), threads=[])
    other = SimpleNamespace(name="다른", me=object(), threads=[])
    home.text_channels = [FakeText(1, "일반", home), FakeText(2, "🤩┃십덕", home), FakeText(3, "공지", home, can_send=False)]
    other.text_channels = [FakeText(10, "십덕", other), FakeText(11, "외부", other)]
    by_id = {c.id: c for g in (home, other) for c in g.text_channels}
    bot = SimpleNamespace(guilds=[other, home], user=None, get_channel=by_id.get)
    return channel_resolver.make_channel_resolver(bot), FakeThread, home


def test_resolver_prefers_origin_guild_then_others(monkeypatch):
    resolve, _, _ = _fake_discord_env(monkeypatch)
    assert resolve("🤩십덕", 1) == (2, "#🤩┃십덕")      # 다른 서버의 '십덕'보다 요청 서버 우선
    assert resolve("외부", 1) == (11, "#외부")          # 요청 서버에 없으면 다른 서버
    assert resolve("<#11>", 1) == (11, "#외부")
    assert resolve("11", 1) == (11, "#외부")
    assert resolve("없는채널", 1)[0] is None


def test_resolver_rejects_channels_without_permission(monkeypatch):
    resolve, FakeThread, home = _fake_discord_env(monkeypatch)
    assert resolve("공지", 1)[0] is None
    assert resolve("3", 1)[0] is None
    home.me = None                                          # 권한 확인 불가 → 거부
    assert resolve("2", 1)[0] is None


def test_resolver_skips_archived_threads(monkeypatch):
    resolve, FakeThread, home = _fake_discord_env(monkeypatch)
    t = FakeThread(20, "회의록", home)
    t.archived = True
    home.threads = [t]
    assert resolve("회의록", 1)[0] is None
    t.archived = False
    assert resolve("회의록", 1) == (20, "#회의록")
