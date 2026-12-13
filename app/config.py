import os
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_ENV = os.getenv("APP_ENV", "dev")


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

    @model_validator(mode="after")
    def check_prod(self) -> "Settings":
        if self.app_env == "prod" and self.sql_echo:
            raise ValueError("SQL_ECHO must be disabled in prod")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
