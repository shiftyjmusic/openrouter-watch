from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from typing import Any

from fastapi import APIRouter

from .. import secrets
from ..errors import AppError
from .deps import ServicesDep

router = APIRouter(prefix="/api", tags=["permissions"])


async def _probe(awaitable: Awaitable[Any]) -> dict[str, Any]:
    try:
        await awaitable
        return {"ok": True, "error": None, "message": None}
    except AppError as exc:
        return {"ok": False, "error": exc.code, "message": exc.message}


@router.get("/permissions")
async def get_permissions(services: ServicesDep) -> dict[str, Any]:
    credits_read, keys_read, policies_read = await asyncio.gather(
        _probe(services.credits.get_credits()),
        _probe(services.keys.list_keys()),
        _probe(services.policies.check_read()),
    )
    return {
        "management_key": secrets.get_management_key_status(),
        "checks": {
            "credits_read": credits_read,
            "keys_read": keys_read,
            "policies_read": policies_read,
        },
        "writes": "verified_on_demand",
    }
