"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for CareFlow AI HealthFlow MVP."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CareFlow AI - HealthFlow MVP"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://careflow:careflow_dev@localhost:5432/careflow_ai"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    llm_provider: Literal["mock", "azure_openai"] = "mock"
    policy_version: str = "healthflow-policy-v1.0.0"

    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"

    demo_auth_enabled: bool = True
    demo_auth_secret: str = "local-dev-demo-secret-change-me"

    kill_switch_enabled: bool = False
    queue_paused: bool = False
    max_connector_retries: int = 3


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
