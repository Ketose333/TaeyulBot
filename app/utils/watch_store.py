"""웹페이지·RSS 변경 감시 항목 영속 저장소(data/watches.json)."""
from __future__ import annotations

import asyncio
import hashlib
import os
import uuid
from datetime import datetime

from app.utils.date_utils import kst_now
from app.utils.json_store import atomic_write_json, read_json
from app.utils.web_tools import extract_feed_latest, extract_readable_text

WATCHES_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "watches.json")
MAX_WATCHES = 20
WATCH_LOCK = asyncio.Lock()


def load_watches(path: str | None = None) -> list[dict]:
    data = read_json(path or WATCHES_PATH, default=[])
    return data if isinstance(data, list) else []


def save_watches(items: list[dict], path: str | None = None) -> None:
    atomic_write_json(path or WATCHES_PATH, items)


def compute_watch_snapshot(raw_text: str) -> tuple[str, str, str, str]:
    """웹 응답에서 (kind, digest, title_summary, item_link)를 계산한다."""
    feed = extract_feed_latest(raw_text)
    if feed is not None:
        title, link = feed
        digest = hashlib.sha256(f"{title}\n{link}".encode("utf-8")).hexdigest()[:16]
        return "feed", digest, title[:120], link

    title, body = extract_readable_text(raw_text)
    normalized = body[:50_000]
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return "page", digest, (title or "본문 변경")[:120], ""


def add_watch(
    channel_id: int,
    name: str,
    url: str,
    *,
    kind: str,
    digest: str,
    summary: str,
    now: datetime | None = None,
    path: str | None = None,
) -> dict:
    cleaned_name = " ".join((name or "").split())[:40]
    if not cleaned_name:
        raise ValueError("감시 이름을 입력해주세요.")
    items = load_watches(path)
    if len(items) >= MAX_WATCHES:
        raise ValueError(f"감시 항목은 최대 {MAX_WATCHES}개까지 등록할 수 있습니다.")
    now_str = (now or kst_now()).strftime("%Y-%m-%d %H:%M")
    entry = {
        "id": uuid.uuid4().hex[:6],
        "channel_id": int(channel_id),
        "name": cleaned_name,
        "url": url.strip(),
        "kind": kind,
        "last_digest": digest,
        "last_summary": summary,
        "last_checked": now_str,
        "error_count": 0,
    }
    items.append(entry)
    save_watches(items, path)
    return entry


def remove_watch(watch_id: str, path: str | None = None) -> dict | None:
    items = load_watches(path)
    target_id = (watch_id or "").strip().lower()
    kept = []
    removed = None
    for item in items:
        if item.get("id", "").lower() == target_id and removed is None:
            removed = item
        else:
            kept.append(item)
    if removed is not None:
        save_watches(kept, path)
    return removed


def update_watch_state(
    watch_id: str,
    *,
    digest: str | None = None,
    summary: str | None = None,
    error: bool = False,
    now: datetime | None = None,
    path: str | None = None,
) -> None:
    items = load_watches(path)
    now_str = (now or kst_now()).strftime("%Y-%m-%d %H:%M")
    changed = False
    for item in items:
        if item.get("id") == watch_id:
            item["last_checked"] = now_str
            if error:
                item["error_count"] = int(item.get("error_count", 0)) + 1
            else:
                item["error_count"] = 0
                if digest is not None:
                    item["last_digest"] = digest
                if summary is not None:
                    item["last_summary"] = summary
            changed = True
            break
    if changed:
        save_watches(items, path)
