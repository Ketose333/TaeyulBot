"""오너 전용 런타임 장기 기억.

Git이 추적하는 app/persona/MEMORY.md는 사람이 직접 고치는 원문으로 두고, 봇이 대화 중에
스스로 남기는 기억은 Git 제외 경로(data/memory/MEMORY.md)에 쌓는다. 서버에서 봇이 쓴
내용 때문에 `git pull` 배포가 충돌하지 않게 하기 위함이다.
"""
import os
import threading
from datetime import datetime, timedelta, timezone

from langchain_core.tools import tool

KST = timezone(timedelta(hours=9))
MEMORY_PATH = os.path.realpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "memory", "MEMORY.md")
)
MAX_NOTE_CHARS = 300
MAX_ENTRIES = 200
_HEADER = "# 런타임 기억 (봇이 오너 대화에서 직접 기록)\n"
_lock = threading.Lock()


def _read_entries(path: str = None) -> list[str]:
    path = path or MEMORY_PATH
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [line[2:].rstrip("\n") for line in f if line.startswith("- ")]


def _write_entries(entries: list[str], path: str = None) -> None:
    path = path or MEMORY_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(_HEADER + "".join(f"- {e}\n" for e in entries))
    os.replace(tmp, path)


def read_runtime_memory(path: str = None) -> str:
    """시스템 프롬프트에 넣을 런타임 기억 블록. 비어 있으면 빈 문자열."""
    entries = _read_entries(path)
    if not entries:
        return ""
    return "## 런타임 기억 (최근 기록, 번호는 forget_memory용)\n" + "\n".join(
        f"{i}. {e}" for i, e in enumerate(entries, 1)
    )


def add_memory(note: str, now: datetime = None, path: str = None) -> str:
    note = " ".join((note or "").split())
    if not note:
        return "기록할 내용이 비어 있습니다."
    if len(note) > MAX_NOTE_CHARS:
        return f"기억은 {MAX_NOTE_CHARS}자 이하의 한 문장으로 요약해 주세요."
    stamp = (now or datetime.now(KST)).strftime("%Y-%m-%d")
    with _lock:
        entries = _read_entries(path)
        if any(e.split("] ", 1)[-1] == note for e in entries):
            return "이미 같은 기억이 있습니다."
        entries.append(f"[{stamp}] {note}")
        dropped = max(0, len(entries) - MAX_ENTRIES)
        _write_entries(entries[dropped:], path)
    return "기억했습니다." + (f" (오래된 기억 {dropped}개 정리)" if dropped else "")


def remove_memory(index: int, path: str = None) -> str:
    with _lock:
        entries = _read_entries(path)
        if not 1 <= index <= len(entries):
            return f"{index}번 기억이 없습니다(현재 {len(entries)}개)."
        removed = entries.pop(index - 1)
        _write_entries(entries, path)
    return f"삭제했습니다: {removed}"


@tool
def remember(note: str) -> str:
    """한 문장을 장기 기억에 남긴다.
    오너가 "기억해", "외워", "잊지 마"처럼 명시적으로 요청하면 내용이 사소하거나 장난 같아도 중요도를 따지지 말고 반드시 기록한다.
    명시적 요청이 없을 때는 앞으로도 유지될 결정·선호·지시만 스스로 기록한다.
    비밀번호·토큰 같은 민감 정보만은 요청이 있어도 기록하지 않는다."""
    return add_memory(note)


@tool
def forget_memory(index: int) -> str:
    """런타임 기억 목록에서 해당 번호의 기억을 삭제한다. 번호는 시스템 프롬프트의 런타임 기억 목록 기준."""
    return remove_memory(int(index))


MEMORY_TOOLS = [remember, forget_memory]
