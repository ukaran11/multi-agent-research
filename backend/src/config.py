from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    google_api_key: str
    tavily_api_key: str

    environment: str = "development"
    port: int = 8000
    cors_origins: str = "http://localhost:5173"

    # Gemini 3.1 Pro — latest as of May 2026
    model: str = "gemini-3.1-pro-preview"

    model_config = {"env_file": ".env", "case_sensitive": False}


@lru_cache
def get_settings() -> Settings:
    return Settings()
