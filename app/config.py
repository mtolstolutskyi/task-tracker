import os
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_ENV = os.getenv("APP_ENV", "dev")
DEV_JWT_SECRET = "dev-only-secret-not-for-production-0000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", f".env.{APP_ENV}"), extra="ignore")

    app_env: Literal["dev", "prod"] = "dev"
    app_name: str = "Task Tracker API"
    database_url: str = "sqlite:///./tracker.db"
    sql_echo: bool = False
    docs_enabled: bool = True
    upload_dir: str = "storage"
    max_upload_mb: int = 5
    report_dir: str = "reports"
    report_delay_seconds: float = 0.0
    holidays_api_url: str = "https://date.nager.at/api/v3"
    holidays_country: str = "UA"
    external_timeout: float = 3.0
    external_retries: int = 2
    holidays_cache_ttl: int = 24 * 3600
    jwt_secret: SecretStr = SecretStr(DEV_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "task-tracker"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    bcrypt_rounds: int = 12
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    force_https: bool = False
    hsts_seconds: int = 31536000

    @model_validator(mode="after")
    def check_prod(self) -> "Settings":
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        if self.app_env == "prod" and self.sql_echo:
            raise ValueError("SQL_ECHO must be disabled in prod")
        if self.app_env == "prod" and "*" in self.cors_origin_list:
            raise ValueError("CORS_ORIGINS must list exact origins in prod")
        if self.app_env == "prod" and self.jwt_secret.get_secret_value() == DEV_JWT_SECRET:
            raise ValueError("Set JWT_SECRET for prod")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
