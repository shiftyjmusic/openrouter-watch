from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .deps import ServicesDep

router = APIRouter(prefix="/api", tags=["policies"])


class PolicyApplyRequest(BaseModel):
    policy_id: str | None = None
    name: str | None = None
    allowed_providers: list[str] = Field(default_factory=list)
    key_hashes: list[str] = Field(default_factory=list)


@router.get("/policies")
async def get_policies(services: ServicesDep) -> dict[str, Any]:
    return await services.policies.overview()


@router.post("/policies/apply")
async def apply_policy(
    body: PolicyApplyRequest, services: ServicesDep
) -> dict[str, Any]:
    return await services.policies.apply(
        policy_id=body.policy_id,
        name=body.name,
        allowed_providers=body.allowed_providers,
        key_hashes=body.key_hashes,
    )


@router.delete("/policies/{policy_id}")
async def delete_policy(policy_id: str, services: ServicesDep) -> dict[str, Any]:
    return await services.policies.delete(policy_id)
