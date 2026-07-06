from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-5"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    database_url: str = "sqlite:////app/data/hotel.db"
    chroma_persist_dir: str = "/app/data/chroma"

    frontend_origin: str = "http://localhost:3000"

    rate_limit_requests: int = 30
    rate_limit_window_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
