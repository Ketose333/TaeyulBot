import os


DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image"
DEFAULT_GEMINI_IMAGE_FALLBACK_MODEL = "gemini-2.5-flash-image"
DEFAULT_GEMINI_TTS_MODEL = "gemini-2.5-flash-preview-tts"


def get_discord_token() -> str:
    return os.environ["DISCORD_TOKEN"]


GUILD_ID = os.getenv("GUILD_ID")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LANGCHAIN_API_KEY = os.getenv("LANGCHAIN_API_KEY", "")
OWNER_DISCORD_ID = os.getenv("OWNER_DISCORD_ID", "").strip()


def _env_or_default(name: str, default: str) -> str:
    value = os.getenv(name, "").strip()
    return value or default


def get_gemini_model() -> str:
    return _env_or_default("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)


def get_groq_model() -> str:
    return _env_or_default("GROQ_MODEL", DEFAULT_GROQ_MODEL)


def get_gemini_image_model() -> str:
    return _env_or_default("GEMINI_IMAGE_MODEL", DEFAULT_GEMINI_IMAGE_MODEL)


def get_gemini_image_fallback_model() -> str:
    return _env_or_default("GEMINI_IMAGE_FALLBACK_MODEL", DEFAULT_GEMINI_IMAGE_FALLBACK_MODEL)


def get_gemini_tts_model() -> str:
    return _env_or_default("GEMINI_TTS_MODEL", DEFAULT_GEMINI_TTS_MODEL)


def is_image_generation_enabled() -> bool:
    """이미지 생성 도구 노출 여부. Gemini 무료 티어 이미지 모델 쿼터가 0이라 기본값은 꺼짐."""
    return os.getenv("ENABLE_IMAGE_GENERATION", "").strip().lower() in {"1", "true", "yes", "on"}


def get_runner_token() -> str:
    """PC 실행기 공유 토큰. 비어 있으면 실행기 허브를 열지 않는다."""
    return os.getenv("RUNNER_TOKEN", "").strip()


def get_runner_port() -> int:
    return int(os.getenv("RUNNER_PORT", "8765") or 8765)


def get_rp_safety_style() -> str:
    return (os.getenv("RP_SAFETY_STYLE", "default") or "default").strip().lower()
