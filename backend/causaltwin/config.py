"""Application settings loaded from environment variables / .env."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "CausalTwin"
    environment: str = "dev"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Base seed for every stochastic component (simulator, discovery, models).
    random_seed: int = 42

    # Narration (natural-language explanations). "mock" needs no external service.
    narration_mode: Literal["mock", "llm"] = "mock"
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    # Directory with the published evaluation reports (default: <repo>/evaluation).
    evaluation_dir: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
