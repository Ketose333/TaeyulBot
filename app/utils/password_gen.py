"""암호학적 난수(secrets) 기반 즉석 비밀번호 생성기(저장·로깅 없음)."""
from __future__ import annotations

import secrets
import string

DEFAULT_LENGTH = 24
MIN_LENGTH = 8
MAX_LENGTH = 64
DEFAULT_SPECIAL = "!@#$%^&*_-+="

_UPPER = string.ascii_uppercase
_LOWER = string.ascii_lowercase
_DIGITS = string.digits
_ALLOWED_SPECIAL_POOL = set(string.punctuation) - {"`", "\\"}


def sanitize_special_chars(raw: str | None) -> str:
    """특수문자 입력을 정제한다. '없음'/빈 문자열이면 특수문자 미사용."""
    text = (raw or "").strip()
    if not text or text.lower() in ("없음", "none", "no", "off"):
        return ""
    # 중복 제거 및 공백·백틱·역슬래시(Discord 코드블록/이스케이프 깨짐 방지) 제외
    seen: list[str] = []
    for ch in text:
        if ch in _ALLOWED_SPECIAL_POOL and ch not in seen:
            seen.append(ch)
    return "".join(seen)


def generate_password(length: int = DEFAULT_LENGTH, special_chars: str | None = DEFAULT_SPECIAL) -> str:
    """대문자·소문자·숫자(+특수문자) 각 1자 이상을 포함하는 암호학적 난수 비밀번호를 생성한다."""
    if not (MIN_LENGTH <= length <= MAX_LENGTH):
        raise ValueError(f"길이는 {MIN_LENGTH}~{MAX_LENGTH}자 사이로 지정해주세요.")

    special = sanitize_special_chars(special_chars)
    required_groups = [_UPPER, _LOWER, _DIGITS]
    if special:
        required_groups.append(special)

    pool = "".join(required_groups)
    chars = [secrets.choice(group) for group in required_groups]
    chars.extend(secrets.choice(pool) for _ in range(length - len(chars)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)
