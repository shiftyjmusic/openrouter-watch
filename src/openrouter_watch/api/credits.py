from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from .deps import ServicesDep

router = APIRouter(prefix="/api", tags=["credits"])


@router.get("/credits")
async def credits(services: ServicesDep) -> dict[str, Any]:
    return await services.credits.get_credits()
