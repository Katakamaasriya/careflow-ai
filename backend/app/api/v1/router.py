"""Root API v1 router."""

from fastapi import APIRouter

from app.api.v1.alerts import router as alerts_router
from app.api.v1.demo_scenarios import router as demo_scenarios_router
from app.api.v1.health import router as health_router
from app.api.v1.locations import router as locations_router
from app.api.v1.workflow import router as workflow_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(workflow_router)
api_v1_router.include_router(locations_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(demo_scenarios_router)
