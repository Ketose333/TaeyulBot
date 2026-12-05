import os


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_LITE_MODEL = "gemini-3.1-flash-lite"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_GROQ_LITE_MODEL = "openai/gpt-oss-20b"
DEFAULT_GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image"
DEFAULT_GEMINI_IMAGE_FALLBACK_MODEL = "gemini-2.5-flash-image"
DEFAULT_GEMINI_TTS_MODEL = "gemini-2.5-flash-preview-tts"

CHAT_CONTEXT_WINDOW = 12
RP_CONTEXT_WINDOW = 20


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


# /모델선정 선택지. 2026-12-05 서버에서 도구 호출까지 실측해 동작한 모델만 넣는다.
# (Pro 계열은 무료 키 쿼터 소진, gemini-2.5-pro·2.5-flash-lite는 404라 제외)
# (공급자, 모델 ID, 표시할 모델명)
MODEL_CATALOG = [
    ("gemini", "gemini-3.8-flash", "Gemini 3.8 Flash"),
    ("gemini", "gemini-3.7-flash", "Gemini 3.7 Flash"),
    ("gemini", "gemini-3.6-flash", "Gemini 3.6 Flash"),
    ("gemini", "gemini-3.5-flash", "Gemini 3.5 Flash"),
    ("gemini", "gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"),
    ("gemini", "gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite"),
    ("gemini", "gemini-3-flash-preview", "Gemini 3 Flash Preview"),
    ("gemini", "gemini-2.5-flash", "Gemini 2.5 Flash"),
    ("gemini", "gemini-flash-latest", "Gemini Flash Latest"),
    ("gemini", "gemini-flash-lite-latest", "Gemini Flash-Lite Latest"),
    ("groq", "openai/gpt-oss-120b", "GPT-OSS 120B"),
    ("groq", "openai/gpt-oss-20b", "GPT-OSS 20B"),
    ("groq", "qwen/qwen3.8-27b", "Qwen 3.8 27B"),
]
# 한 번 호출이 이 시간을 넘거나 실패하면 재시도 없이 다음 폴백으로 넘어간다.
LLM_TIMEOUT_SECONDS = 30
LLM_AGENT_TIMEOUT_SECONDS = 55
RP_JUDGE_TIMEOUT_SECONDS = 6
MODEL_COOLDOWN_SECONDS = 180
LLM_MAX_RETRIES = 1       # langchain-google-genai: 1 = 재시도 없음(0은 SDK 기본값 6회)
GROQ_MAX_RETRIES = 0      # langchain-groq(OpenAI 방식): 0 = 재시도 없음

# 선택형 OpenAI 호환 무료 폴백 공급자: (provider_id, 표시명, 키 env, 모델 env, 기본 모델, base_url)
OPENAI_COMPAT_PROVIDERS = (
    ("cerebras", "Cerebras", "CEREBRAS_API_KEY", "CEREBRAS_MODEL", "llama-3.3-70b", "https://api.cerebras.ai/v1"),
    ("mistral", "Mistral", "MISTRAL_API_KEY", "MISTRAL_MODEL", "mistral-small-latest", "https://api.mistral.ai/v1"),
    ("openrouter", "OpenRouter", "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "openrouter/free", "https://openrouter.ai/api/v1"),
    ("github", "GitHub Models", "GITHUB_MODELS_TOKEN", "GITHUB_MODELS_MODEL", "openai/gpt-4o-mini", "https://models.github.ai/inference"),
)


def get_openai_compat_fallbacks() -> list[tuple[str, str, str, str, str]]:
    """API 키가 설정된 OpenAI 호환 폴백 공급자 목록을 반환한다.
    각 항목: (provider_id, label, base_url, api_key, model)
    """
    configured = []
    for provider_id, label, key_env, model_env, default_model, base_url in OPENAI_COMPAT_PROVIDERS:
        api_key = (os.getenv(key_env) or "").strip()
        if api_key:
            model = _env_or_default(model_env, default_model)
            configured.append((provider_id, label, base_url, api_key, model))
    return configured


def resolve_model_choice(value: str) -> tuple[str, str]:
    """채널 설정값을 (공급자, 모델 ID)로 바꾼다. 예전 값 "Gemini"/"Groq"와 카탈로그 밖 값은 공급자 기본 모델."""
    text = (value or "").strip()
    if text.lower() == "groq":
        return "groq", get_groq_model()
    provider, _, model = text.partition(":")
    provider = provider.lower()
    if model and any(p == provider and m == model for p, m, _ in MODEL_CATALOG):
        return provider, model
    if provider == "groq":
        return "groq", get_groq_model()
    return "gemini", get_gemini_model()


def model_display_name(provider: str, model: str) -> str:
    for p, m, label in MODEL_CATALOG:
        if p == provider and m == model:
            return label
    return model


def model_label(provider: str, model: str) -> str:
    for p, m, label in MODEL_CATALOG:
        if p == provider and m == model:
            return f"{label} (`{m}`)"
    return f"{'Groq' if provider == 'groq' else 'Gemini'} (`{model}`)"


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
