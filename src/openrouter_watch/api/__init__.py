from __future__ import annotations

from fastapi import APIRouter

from . import credits, keys, models, permissions, policies, quickstarts, settings

api_router = APIRouter()
api_router.include_router(models.router)
api_router.include_router(credits.router)
api_router.include_router(policies.router)
api_router.include_router(keys.router)
api_router.include_router(quickstarts.router)
api_router.include_router(settings.router)
api_router.include_router(permissions.router)
