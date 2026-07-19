from typing import List, Optional, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "NyayBot"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    APP_VERSION: str = "1.0.0"

    # API
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: Union[str, List[str]] = Field(
        default=["http://localhost:3000", "http://localhost:8000", "http://localhost:5173"],
        description="Comma-separated list or JSON array of allowed CORS origins"
    )

    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 40

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TOKEN_BLACKLIST_TTL: int = 86400

    # ──────────────────────────────────────────────
    # Rate Limiting
    # ──────────────────────────────────────────────
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: str = "100/minute"
    RATE_LIMIT_AUTH: str = "5/minute"
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60
    RATE_LIMIT_AUTH_REQUESTS: int = 5
    RATE_LIMIT_AUTH_WINDOW: int = 60

    # Security
    BCRYPT_ROUNDS: int = 12
    MAX_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_DURATION_MINUTES: int = 15

    # ──────────────────────────────────────────────
    # Translation Service
    # ──────────────────────────────────────────────
    # Supported providers: "google", "sarvam", "mock"
    TRANSLATION_PROVIDER: str = "google"
    TRANSLATION_CACHE_TTL: int = 86400  # 24 hours
    TRANSLATION_TIMEOUT_SECONDS: int = 30
    TRANSLATION_MAX_RETRIES: int = 3
    TRANSLATION_RETRY_DELAY_SECONDS: float = 1.0
    TRANSLATION_BATCH_SIZE: int = 50
    TRANSLATION_ENABLE_METRICS: bool = True

    # Google Cloud Translation
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    GOOGLE_PROJECT_ID: Optional[str] = None
    GOOGLE_TRANSLATION_API_KEY: Optional[str] = None
    GOOGLE_TRANSLATION_LOCATION: str = "global"

    # Sarvam AI Translation
    SARVAM_API_KEY: Optional[str] = None
    SARVAM_TRANSLATE_URL: str = "https://api.sarvam.ai/translate"
    SARVAM_TRANSLITERATE_URL: str = "https://api.sarvam.ai/transliterate"
    SARVAM_ASR_URL: str = "https://api.sarvam.ai/asr"
    SARVAM_TTS_URL: str = "https://api.sarvam.ai/tts"
    SARVAM_MAX_TEXT_LENGTH: int = 5000

    # NVIDIA NIM
    NVIDIA_NIM_URL: str = "http://localhost:8001/v1"
    NVIDIA_NIM_API_KEY: Optional[str] = None

    # ──────────────────────────────────────────────
    # LLM Provider Settings
    # ──────────────────────────────────────────────
    # Supported values: "ollama", "nvidia", "openai", "gemini", "claude", "mock"
    LLM_TYPE: str = "ollama"
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_TOKENS: int = 2048
    LLM_FALLBACK_ENABLED: bool = True

    # Ollama
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"

    # NVIDIA NIM
    NVIDIA_NIM_URL: str = "http://localhost:8001/v1"
    NVIDIA_API_KEY: Optional[str] = None
    MODEL_NAME: str = "meta/llama-3.3-70b-instruct"

    # OpenAI (future)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o"

    # Google Gemini (future)
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-pro"

    # Anthropic Claude (future)
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-20240620"

    # ──────────────────────────────────────────────
    # Voice Pipeline Settings
    # ──────────────────────────────────────────────
    VOICE_ENABLED: bool = True
    VOICE_MAX_FILE_SIZE_MB: int = 10
    VOICE_MAX_DURATION_SECONDS: int = 60
    VOICE_CACHE_TTL: int = 86400  # 24 hours
    VOICE_ENABLE_NOISE_FILTERING: bool = False  # Future: requires additional lib
    VOICE_DEFAULT_LANGUAGE: str = "en"
    VOICE_AUTO_DETECT_LANGUAGE: bool = True

    # ──────────────────────────────────────────────
    # Semantic Search Settings
    # ──────────────────────────────────────────────
    # Embedding model: all-MiniLM-L6-v2 (384 dims), all-mpnet-base-v2 (768 dims)
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_CACHE_TTL: int = 86400  # 24 hours

    # FAISS vector store
    VECTOR_INDEX_PATH: str = "data/faiss_index.index"
    VECTOR_INDEX_METADATA_PATH: str = "data/faiss_index.metadata.pkl"

    # Search settings
    SEARCH_TOP_K: int = 5
    SEARCH_CACHE_TTL: int = 3600  # 1 hour
    SEARCH_HYBRID_ALPHA: float = 0.5  # Weight for vector vs keyword (0.5 = equal)
    SEARCH_RRF_K: int = 60  # RRF constant for result fusion

    # Chunking settings
    CHUNK_SIZE: int = 1000  # characters
    CHUNK_OVERLAP: int = 200  # characters
    CHUNK_MIN_SIZE: int = 100  # minimum chunk size

    # Background indexing
    BACKGROUND_INDEXING_ENABLED: bool = True
    BACKGROUND_INDEXING_INTERVAL: int = 300  # 5 minutes

    # ──────────────────────────────────────────────
    # Analytics Settings
    # ──────────────────────────────────────────────
    ANALYTICS_ENABLED: bool = True
    ANALYTICS_RETENTION_DAYS: int = 90  # Keep raw events for 90 days
    ANALYTICS_AGGREGATION_ENABLED: bool = True
    ANALYTICS_AGGREGATION_SCHEDULE: str = "0 0 * * *"  # Daily at midnight (cron)
    ANALYTICS_BATCH_SIZE: int = 1000  # Events per batch

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # ──────────────────────────────────────────────
    # Validators
    # ──────────────────────────────────────────────

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith('[') and v.endswith(']'):
                import json
                try:
                    return json.loads(v)
                except json.JSONDecodeError:
                    pass
            return [origin.strip() for origin in v.split(',') if origin.strip()]
        return v

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if v and v.startswith("postgresql://") and "+asyncpg" not in v:
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    @field_validator("TRANSLATION_PROVIDER", mode="before")
    @classmethod
    def validate_translation_provider(cls, v: str) -> str:
        valid = {"google", "sarvam", "mock"}
        if v.lower() not in valid:
            raise ValueError(f"TRANSLATION_PROVIDER must be one of: {', '.join(sorted(valid))}")
        return v.lower()

    @field_validator("LLM_TYPE", mode="before")
    @classmethod
    def validate_llm_type(cls, v: str) -> str:
        valid = {"ollama", "nvidia", "openai", "gemini", "claude", "mock"}
        if v.lower() not in valid:
            raise ValueError(f"LLM_TYPE must be one of: {', '.join(sorted(valid))}")
        return v.lower()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()