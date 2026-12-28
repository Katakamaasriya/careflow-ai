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
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://careflow:careflow_dev@localhost:5432/careflow_ai"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    llm_provider: Literal["mock", "azure_openai"] = "mock"
    policy_version: str = "healthflow-policy-v1.0.0"

    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"

    auth_mode: Literal["demo", "local_jwt", "oidc"] = "local_jwt"
    demo_auth_enabled: bool = False
    demo_auth_secret: str = "local-dev-demo-secret-change-me"

    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_ttl_minutes: int = 30
    jwt_issuer: str = "careflow-ai"
    jwt_audience: str = "careflow-ai-api"

    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""
    entra_tenant_id: str = ""

    default_admin_email: str = ""
    default_admin_password: str = ""

    kill_switch_enabled: bool = False
    queue_paused: bool = False
    max_connector_retries: int = 3

    def effective_jwks_url(self) -> str:
        if self.oidc_jwks_url:
            return self.oidc_jwks_url
        if self.entra_tenant_id:
            return (
                f"https://login.microsoftonline.com/{self.entra_tenant_id}"
                "/discovery/v2.0/keys"
            )
        return ""

    def validate_security_settings(self) -> None:
        if self.app_env == "test":
            return
        if not self.debug and (self.demo_auth_enabled or self.auth_mode == "demo"):
            raise RuntimeError(
                "Demo authentication cannot be enabled when DEBUG=false."
            )
        if self.auth_mode == "local_jwt" and not self.debug:
            if len(self.jwt_secret) < 32:
                raise RuntimeError(
                    "JWT_SECRET must be at least 32 characters when DEBUG=false."
                )
        if self.auth_mode == "oidc":
            if not (self.oidc_issuer and self.oidc_audience and self.effective_jwks_url()):
                raise RuntimeError(
                    "OIDC_ISSUER, OIDC_AUDIENCE, and OIDC_JWKS_URL (or ENTRA_TENANT_ID) "
                    "are required when AUTH_MODE=oidc."
                )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
