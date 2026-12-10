"""CarbonQ central configuration — single source of truth.

All environment access goes through ``get_settings()``. No module outside
this file may call ``os.getenv`` for operational configuration.
"""

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment / .env files."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: str = "development"  # development | staging | production
    DATABASE_URL: str = "sqlite:///./carbonq.db"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    # Explicit offline mode for tests/dev only. Production must be true.
    OLLAMA_ENABLED: bool = False
    ALLOWED_ORIGINS: str = "http://localhost:3000"
    LOG_LEVEL: str = "INFO"
    RATE_LIMIT: str = "100/minute"
    MODEL_PATH: str = "./data/checkpoints"
    FACTOR_REGISTRY_PATH: str = "./data/factors"
    MODEL_VERSION: str = "hybrid-lgbm-residual:v1.3.0"
    # Auth & Assurance (must be overridden in production via environment)
    JWT_SECRET: str = "CHANGE_ME_dev_only_insecure_secret"
    DOSSIER_SIGNING_KEY: str = "CHANGE_ME_dev_only_dossier_signing_key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    # Refresh tokens outlive a laptop sleep / backgrounded tab. They are only
    # accepted by /auth/refresh and never by a resource endpoint.
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    # Dynamic grid factor feed (Roadmap #1). Disabled by default so
    # offline/dev/test runs always resolve the certified CEA static factor.
    GRID_FEED_ENABLED: bool = False
    GRID_FEED_URL: str = ""
    GRID_FEED_TIMEOUT_S: float = 1.5
    GRID_CACHE_TTL_S: int = 900
    LIVE_WEATHER_CONTEXT_ENABLED: bool = False

    @property
    def allowed_origins(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @field_validator("APP_ENV")
    @classmethod
    def _validate_env(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ("development", "staging", "production"):
            raise ValueError("APP_ENV must be development|staging|production")
        return v

    def assert_production_safe(self) -> None:
        """Fail closed on insecure production configuration."""
        if self.APP_ENV != "production":
            return
        bad_defaults = (
            "carbonq:carbonq" in self.DATABASE_URL
            or "CHANGE_ME" in self.DATABASE_URL
            or "carbonq_secure_dev_pass" in self.DATABASE_URL
            or self.JWT_SECRET.startswith("CHANGE_ME")
            or "dev_insecure" in self.JWT_SECRET
            or len(self.JWT_SECRET) < 32
            or self.DOSSIER_SIGNING_KEY.startswith("CHANGE_ME")
            or self.DOSSIER_SIGNING_KEY == "dev"
            or len(self.DOSSIER_SIGNING_KEY) < 32
            or not self.DATABASE_URL.startswith("postgresql")
            or self.ALLOWED_ORIGINS.strip() in ("*", "")
        )
        if bad_defaults:
            raise RuntimeError(
                "Refusing to boot production with placeholder or SQLite DATABASE_URL, "
                "JWT_SECRET shorter than 32 characters, or wildcard ALLOWED_ORIGINS."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.assert_production_safe()
    return settings


settings = get_settings()
