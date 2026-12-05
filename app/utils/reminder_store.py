"""예약·반복 알림 저장소와 도구.

시각은 모두 한국시간(KST, UTC+9, 서머타임 없음)으로 해석한다. 저장소는 data/reminders.json
(Git 제외)이며 재시작 후에도 유지된다. 발송은 app/services/reminder_scheduler.py가 담당한다.
"""
import os
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone

from langchain_core.tools import tool

from app.utils.json_store import atomic_write_json, read_json

KST = timezone(timedelta(hours=9))
REMINDERS_PATH = os.path.realpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "reminders.json")
)
MAX_REMINDERS = 50
MAX_MESSAGE_CHARS = 500
_lock = threading.Lock()

_RELATIVE = re.compile(r"^\+(\d+)\s*(m|min|분|h|시간|d|일)$")
_UNIT_MINUTES = {"m": 1, "min": 1, "분": 1, "h": 60, "시간": 60, "d": 1440, "일": 1440}


def parse_when(when: str, now: datetime) -> tuple[datetime, str]:
    """`+30m`·`+2h`·`HH:MM`·`YYYY-MM-DD HH:MM`을 KST 시각으로 바꾼다. (due, daily_time)을 돌려준다."""
    text = (when or "").strip()
    rel = _RELATIVE.match(text)
    if rel:
        minutes = int(rel.group(1)) * _UNIT_MINUTES[rel.group(2)]
        if minutes > _RELATIVE_MAX_MINUTES:
            raise ValueError("상대 시각은 1년 이내로 지정해 주세요.")
        return now + timedelta(minutes=minutes), ""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if hour > 23 or minute > 59:
            raise ValueError("시각은 00:00~23:59 범위여야 합니다.")
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due <= now:
            due += timedelta(days=1)
        return due, f"{hour:02d}:{minute:02d}"
    try:
        due = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=KST)
    except ValueError:
        raise ValueError("시각 형식은 +30m, +2h, HH:MM, YYYY-MM-DD HH:MM 중 하나여야 합니다.") from None
    if due <= now:
        raise ValueError("이미 지난 시각입니다.")
    return due, f"{due.hour:02d}:{due.minute:02d}"


def _load(path: str) -> list[dict]:
    return read_json(path, default={"items": []}).get("items", [])


def _save(items: list[dict], path: str) -> None:
    atomic_write_json(path, {"items": items})


def add_reminder(channel_id: int, message: str, when: str, repeat_daily: bool = False,
                 now: datetime = None, path: str = None, plain: bool = False,
                 origin_channel_id: int = None, channel_label: str = "") -> str:
    path = path or REMINDERS_PATH
    now = now or datetime.now(KST)
    message = (message or "").strip()
    if not message:
        return "알림 내용이 비어 있습니다."
    if len(message) > MAX_MESSAGE_CHARS:
        return f"알림 내용은 {MAX_MESSAGE_CHARS}자 이하로 줄여 주세요."
    try:
        due, daily_time = parse_when(when, now)
    except ValueError as e:
        return str(e)
    if repeat_daily and not daily_time:
        return "매일 반복 알림은 HH:MM 형식의 시각이 필요합니다."
    with _lock:
        items = _load(path)
        if len(items) >= MAX_REMINDERS:
            return f"알림은 최대 {MAX_REMINDERS}개까지 등록할 수 있습니다."
        item = {
            "id": uuid.uuid4().hex[:6],
            "channel_id": int(channel_id),
            "message": message,
            "due_at": due.isoformat(),
            "daily_time": daily_time if repeat_daily else "",
            "plain": bool(plain),
            "origin_channel_id": int(origin_channel_id if origin_channel_id is not None else channel_id),
        }
        items.append(item)
        _save(items, path)
    kind = f"매일 {daily_time}" if repeat_daily else due.strftime("%Y-%m-%d %H:%M")
    where = f" → {channel_label}" if channel_label else ""
    return f"알림을 등록했습니다 [{item['id']}] {kind} KST{where} — {message}"


def list_reminders_text(channel_id: int = None, path: str = None) -> str:
    items = _load(path or REMINDERS_PATH)
    if channel_id is not None:
        items = [i for i in items
                 if int(channel_id) in (i["channel_id"], i.get("origin_channel_id", i["channel_id"]))]
    if not items:
        return "등록된 알림이 없습니다."
    lines = []
    for i in sorted(items, key=lambda x: x["due_at"]):
        kind = f"매일 {i['daily_time']}" if i["daily_time"] else datetime.fromisoformat(i["due_at"]).strftime("%Y-%m-%d %H:%M")
        lines.append(f"[{i['id']}] {kind} — {i['message']}")
    return "\n".join(lines)


def remove_reminder(reminder_id: str, path: str = None) -> str:
    path = path or REMINDERS_PATH
    with _lock:
        items = _load(path)
        kept = [i for i in items if i["id"] != reminder_id.strip()]
        if len(kept) == len(items):
            return f"알림 [{reminder_id}]을 찾지 못했습니다."
        _save(kept, path)
    return f"알림 [{reminder_id}]을 취소했습니다."


MAX_SEND_FAILURES = 3
_RELATIVE_MAX_MINUTES = 366 * 1440


def _due_at(item: dict):
    try:
        return datetime.fromisoformat(item["due_at"])
    except (KeyError, TypeError, ValueError):
        return None


def collect_due(now: datetime, path: str = None) -> list[dict]:
    """발송 시각이 된 알림을 돌려준다. 저장소는 바꾸지 않으며, 발송 결과는 finish_due로 반영한다.
    형식이 깨진 항목은 건너뛴다(루프가 멈추지 않게)."""
    items = _load(path or REMINDERS_PATH)
    return [i for i in items if (due := _due_at(i)) is not None and due <= now]


SENT, TRANSIENT, PERMANENT = "sent", "transient", "permanent"
# 일시 오류(네트워크·Discord 장애)는 이 기간 동안 계속 재시도한다.
ONCE_RETRY_WINDOW = timedelta(hours=24)
DAILY_RETRY_WINDOW = timedelta(hours=1)


def _advance_daily(item: dict, now: datetime) -> dict:
    nxt = _due_at(item)
    while nxt <= now:  # 봇이 오래 꺼져 있었어도 밀린 횟수만큼 보내지 않는다
        nxt += timedelta(days=1)
    return {**item, "due_at": nxt.isoformat(), "failures": 0}


def finish_due(reminder_id: str, now: datetime, outcome: str, path: str = None) -> None:
    """발송 결과를 반영한다.
    - sent: 1회 알림은 삭제, 매일 알림은 다음 시각으로 이동.
    - transient(일시 오류): 다음 확인 때 재시도. 1회 알림은 24시간, 매일 알림은 1시간이 지나면
      이번 회차만 포기한다(매일 알림은 다음 날로 이동).
    - permanent(채널 삭제·권한 없음): MAX_SEND_FAILURES번 연속이면 알림 자체를 삭제."""
    path = path or REMINDERS_PATH
    with _lock:
        items = _load(path)
        kept = []
        for item in items:
            if item.get("id") != reminder_id:
                kept.append(item)
                continue
            daily = bool(item.get("daily_time"))
            if outcome == SENT:
                if daily:
                    kept.append(_advance_daily(item, now))
            elif outcome == PERMANENT:
                failures = int(item.get("failures", 0)) + 1
                if failures < MAX_SEND_FAILURES:
                    kept.append({**item, "failures": failures})
            else:
                overdue = now - _due_at(item)
                if daily:
                    kept.append(_advance_daily(item, now) if overdue > DAILY_RETRY_WINDOW else item)
                elif overdue <= ONCE_RETRY_WINDOW:
                    kept.append(item)
        _save(kept, path)


def pop_due(now: datetime, path: str = None) -> list[dict]:
    """collect_due + 모두 발송 성공 처리. 테스트·단순 호출용."""
    due = collect_due(now, path)
    for item in due:
        finish_due(item["id"], now, SENT, path)
    return due


def make_reminder_tools(channel_id: int, resolve_channel=None) -> list:
    """요청이 온 채널을 클로저로 캡처한다. resolve_channel(query, origin_id)가 있으면 다른 채널도 지정할 수 있다."""

    @tool
    def schedule_reminder(message: str, when: str, repeat_daily: bool = False,
                          channel: str = "", say_as_is: bool = False) -> str:
        """정해진 시각에 메시지를 보내도록 예약한다("1분 뒤 ~라고 말해", "내일 9시에 알려줘" 등).
        when(한국시간): 상대 시간은 `+1m`·`+5m`·`+90m`처럼 1분 단위부터 자유롭게, `+2h`·`+1d`, 또는 `HH:MM`·`YYYY-MM-DD HH:MM`.
        repeat_daily=True면 매일 같은 시각(HH:MM)에 반복한다.
        channel: 비우면 지금 채널. 다른 채널에 보내려면 채널 이름(이모지 생략 가능)·#멘션·ID를 넣는다.
        say_as_is: True면 '⏰ 알림:' 머리말 없이 message를 봇이 말하듯 그대로 보낸다("~라고 말해" 요청)."""
        target, label = channel_id, ""
        if (channel or "").strip():
            if resolve_channel is None:
                return "다른 채널 지정은 지금 사용할 수 없습니다."
            target, label = resolve_channel(channel, channel_id)
            if target is None:
                return label
        return add_reminder(target, message, when, repeat_daily, plain=say_as_is,
                            origin_channel_id=channel_id, channel_label=label)

    @tool
    def list_reminders() -> str:
        """지금 채널로 가는 알림과 이 채널에서 등록한 알림 목록(ID·시각·내용)을 보여준다."""
        return list_reminders_text(channel_id)

    @tool
    def cancel_reminder(reminder_id: str) -> str:
        """알림 ID로 예약된 알림을 취소한다."""
        return remove_reminder(reminder_id)

    return [schedule_reminder, list_reminders, cancel_reminder]
