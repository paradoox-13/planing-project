from fastapi import APIRouter

from app.api.v1.endpoints import base_data, dashboard, health, imports, inventory, system

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(base_data.router)
api_router.include_router(imports.router)
api_router.include_router(inventory.router)
api_router.include_router(system.router)
