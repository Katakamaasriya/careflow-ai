"""FastAPI application entrypoint — configuration, middleware, and router registration only."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.agent_orchestration import (
    close_postgres_checkpointer,
    init_postgres_checkpointer,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage startup and shutdown resources."""
    init_postgres_checkpointer()
    try:
        yield
    finally:
        close_postgres_checkpointer()


def create_app() -> FastAPI:
    """Create and configure the CareFlow AI FastAPI application."""
    settings = get_settings()
    configure_logging(debug=settings.debug)

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "CareFlow AI (HealthFlow MVP) — Non-clinical hospital workflow automation "
            "using synthetic demonstration data only."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-Demo-Actor",
            "X-Demo-Role",
            "X-Correlation-ID",
        ],
    )

    application.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
