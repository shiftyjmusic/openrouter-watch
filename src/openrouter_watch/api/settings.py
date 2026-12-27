from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from .. import secrets

router = APIRouter(prefix="/api", tags=["settings"])


class SettingsUpdate(BaseModel):
    management_key: str | None = None


@router.get("/settings")
async def get_settings() -> dict[str, Any]:
    return {"management_key": secrets.get_management_key_status()}


@router.put("/settings")
async def update_settings(body: SettingsUpdate) -> dict[str, Any]:
    if "management_key" in body.model_fields_set:
        value = body.management_key
        if value is None or not value.strip():
            secrets.delete_management_key()
        else:
            secrets.set_management_key(value)
    return {"management_key": secrets.get_management_key_status()}
