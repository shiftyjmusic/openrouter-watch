from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ..services.keys import UNSET
from .deps import ServicesDep

router = APIRouter(prefix="/api", tags=["keys"])


class KeyLimitUpdateRequest(BaseModel):
    limit: float | None = None
    limit_reset: str | None = None
    include_byok_in_limit: bool | None = None


@router.patch("/keys/{key_hash}")
async def update_key_limit(
    key_hash: str,
    body: KeyLimitUpdateRequest,
    services: ServicesDep,
) -> dict[str, Any]:
    fields = body.model_fields_set
    return await services.keys.update_key_limit(
        key_hash,
        limit=body.limit if "limit" in fields else UNSET,
        limit_reset=body.limit_reset if "limit_reset" in fields else UNSET,
        include_byok_in_limit=(
            body.include_byok_in_limit if "include_byok_in_limit" in fields else UNSET
        ),
    )
