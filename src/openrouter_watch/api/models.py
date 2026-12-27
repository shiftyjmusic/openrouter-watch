from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from .deps import ServicesDep

router = APIRouter(prefix="/api", tags=["models"])


@router.get("/models")
async def search_models(
    services: ServicesDep,
    q: str = "",
    limit: int = 40,
    refresh: bool = False,
) -> dict[str, Any]:
    return await services.catalog.search_models(q, limit, force=refresh)


@router.get("/providers")
async def providers(
    services: ServicesDep,
    model_id: str = Query(...),
    refresh: bool = False,
) -> dict[str, Any]:
    return await services.pricing.analyze(model_id, force=refresh)
