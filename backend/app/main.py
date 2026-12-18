"""FastAPI application entrypoint — configuration, middleware, and router registration only."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging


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
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
