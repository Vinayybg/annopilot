from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./annopilot.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_dir: str = "./storage"
    model_url: str = "http://localhost:8001"


@lru_cache
def get_settings() -> Settings:
    return Settings()
