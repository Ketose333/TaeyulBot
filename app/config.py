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


def get_rp_safety_style() -> str:
    return (os.getenv("RP_SAFETY_STYLE", "default") or "default").strip().lower()
