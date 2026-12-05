import os

from app.config import (
    get_gemini_image_fallback_model,
    get_gemini_image_model,
    get_gemini_tts_model,
)

# Gemini 이미지/TTS 생성 기본값(환경변수로 교체 가능).
DEFAULT_IMAGE_MODEL = get_gemini_image_model()
DEFAULT_IMAGE_FALLBACK_MODEL = get_gemini_image_fallback_model()
DEFAULT_IMAGE_ASPECT_RATIO = "1:1"

DEFAULT_TTS_MODEL = get_gemini_tts_model()
DEFAULT_TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Fenrir").strip() or "Fenrir"

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AVATAR_DIR = os.path.join(_APP_DIR, "assets", "avatars")
DEFAULT_TAEYUL_REF_IMAGE = os.path.join(AVATAR_DIR, "taeyul.png")
IMAGE_RULES_PATH = os.path.join(_APP_DIR, "persona", "image_rules.md")
