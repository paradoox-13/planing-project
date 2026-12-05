from fastapi import APIRouter

from app.api.v1.endpoints import (
    base_data,
    capacity,
    dashboard,
    execution,
    health,
    imports,
    inventory,
    planning,
    reports,
    system,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(base_data.router)
api_router.include_router(imports.router)
api_router.include_router(inventory.router)
api_router.include_router(capacity.router)
api_router.include_router(planning.router)
api_router.include_router(execution.router)
api_router.include_router(reports.router)
api_router.include_router(system.router)
