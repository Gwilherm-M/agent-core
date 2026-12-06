from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Agent Core API"
    debug: bool = False
    log_level: str = "INFO"
    database_url: str = "sqlite:///./agent_core.db"
    archives_dir: str = "archives"


@lru_cache
def get_settings() -> Settings:
    return Settings()
