"""오류 상세 원인을 요청자 DM으로 안전하게 전달한다(DM 비허용 시 무시).

오너(OWNER_DISCORD_ID)에게는 시크릿을 마스킹한 상세 원인을 보내고,
비오너에게는 내부 경로·설정 상태가 노출되지 않도록 안전한 분류 요약만 보낸다.
"""
from __future__ import annotations

import logging
import os
import re

import discord

log = logging.getLogger(__name__)

_MAX_DETAIL_LEN = 1500
_SECRET_ENV_KEYS = (
    "DISCORD_TOKEN",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "LANGCHAIN_API_KEY",
    "RUNNER_TOKEN",
    "CEREBRAS_API_KEY",
    "MISTRAL_API_KEY",
    "OPENROUTER_API_KEY",
    "GITHUB_MODELS_TOKEN",
)

_REDACT_PATTERNS = [
    re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(
        r"(?i)\b([A-Z0-9_-]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API[-_]?KEY|APIKEY|PRIVATE[-_]?KEY|CREDENTIAL)[A-Z0-9_-]*)"
        r"[\"']?\s*[=:]\s*(?:\"[^\"]*\"|'[^']*'|\S+)"
    ),
    re.compile(r"(?i)([?&](?:key|api_key|token|access_token)=)[^&\s\"']+"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b[MN][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"\blsv2_(?:pt|sk)_[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bcsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"\bAQ\.[A-Za-z0-9._-]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    re.compile(r"[A-Za-z]+://[^\s:/@]+:[^\s@]+@"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*"),
]


def redact_error_text(text: str) -> str:
    """오류 문구에서 런타임 시크릿 값과 API 키·토큰·자격 증명 패턴을 가린다."""
    for env_key in _SECRET_ENV_KEYS:
        secret_val = (os.getenv(env_key) or "").strip()
        if len(secret_val) >= 8 and secret_val in text:
            text = text.replace(secret_val, "[REDACTED]")
    for pattern in _REDACT_PATTERNS:
        text = pattern.sub(
            lambda m: (m.group(1) + "[REDACTED]" if m.group(1).endswith("=") else m.group(1) + " [REDACTED]")
            if m.groups()
            else "[REDACTED]",
            text,
        )
    return text


def _is_owner_user(user: object) -> bool:
    owner_id = (os.getenv("OWNER_DISCORD_ID") or "").strip()
    if not owner_id:
        return False
    user_id = getattr(user, "id", None)
    return user_id is not None and str(user_id) == owner_id


def _classify_safe_error(exc: BaseException) -> str:
    """비오너 사용자에게 노출해도 안전한 오류 분류 요약을 반환한다."""
    text = f"{type(exc).__name__} {exc}".lower()
    if isinstance(exc, TimeoutError) or any(k in text for k in ("timeout", "timed out", "deadline", "504")):
        return "외부 서비스 응답 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요."
    if any(k in text for k in ("429", "rate_limit", "rate limit", "quota", "resource_exhausted")):
        return "요청 한도를 초과했습니다. 잠시 후 다시 시도해 주세요."
    if any(k in text for k in ("500", "502", "503", "unavailable", "overloaded")):
        return "외부 서비스가 일시적으로 불안정합니다. 잠시 후 다시 시도해 주세요."
    return "일시적인 내부 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."


def format_error_detail(context: str, exc: BaseException, *, limit: int = _MAX_DETAIL_LEN) -> str:
    """오너 DM 전송용 오류 상세 문구를 만든다."""
    raw = str(exc).strip()
    detail = f"{type(exc).__name__}: {raw}" if raw else type(exc).__name__
    detail = redact_error_text(detail).replace("```", "'''")
    if len(detail) > limit:
        detail = detail[: limit - 1] + "…"
    return f"⚠️ **{context}**\n```\n{detail}\n```"


def format_safe_error_dm(context: str, exc: BaseException) -> str:
    """비오너 DM 전송용 안전 요약 문구를 만든다."""
    return f"⚠️ **{context}**\n{_classify_safe_error(exc)}"


async def send_error_dm(user: object | None, context: str, exc: BaseException) -> bool:
    """요청자 DM으로 오류 안내를 보낸다. DM이 차단됐거나 실패하면 조용히 건너뛴다."""
    if user is None or getattr(user, "bot", False) or not hasattr(user, "send"):
        return False
    body = format_error_detail(context, exc) if _is_owner_user(user) else format_safe_error_dm(context, exc)
    try:
        await user.send(body)
        return True
    except (discord.Forbidden, discord.HTTPException):
        log.debug("오류 상세 DM 전송 불가(비허용 또는 HTTP 오류): context=%s", context)
        return False
    except Exception:
        log.debug("오류 상세 DM 전송 중 예외 무시: context=%s", context, exc_info=True)
        return False
