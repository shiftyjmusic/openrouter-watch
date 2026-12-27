from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from .deps import ServicesDep

router = APIRouter(prefix="/api", tags=["quickstarts"])


class QuickstartItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    model_id: str = Field(alias="modelId")
    label: str | None = None


class QuickstartListRequest(BaseModel):
    items: list[QuickstartItem] = Field(default_factory=list)


@router.get("/quickstarts")
async def get_quickstarts(services: ServicesDep) -> dict[str, Any]:
    return services.quickstarts.list_items()


@router.put("/quickstarts")
async def set_quickstarts(
    body: QuickstartListRequest, services: ServicesDep
) -> dict[str, Any]:
    items = [item.model_dump(by_alias=True) for item in body.items]
    return services.quickstarts.set_items(items)


@router.post("/quickstarts/reset")
async def reset_quickstarts(services: ServicesDep) -> dict[str, Any]:
    return services.quickstarts.reset()
