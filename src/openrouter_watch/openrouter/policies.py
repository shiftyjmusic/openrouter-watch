from __future__ import annotations

from typing import Any
from urllib.parse import quote

from .client import OpenRouterClient

POLICY_BASE = "/guardrails/policies/model-availability"


async def list_policies(
    client: OpenRouterClient, key: str, workspace_id: str | None
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": 100}
    if workspace_id:
        params["workspace_id"] = workspace_id
    payload = await client.management("GET", POLICY_BASE, key=key, params=params)
    data = payload.get("data")
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


async def get_policy(
    client: OpenRouterClient, key: str, policy_id: str, workspace_id: str | None
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    if workspace_id:
        params["workspace_id"] = workspace_id
    payload = await client.management(
        "GET",
        f"{POLICY_BASE}/{quote(policy_id, safe='')}",
        key=key,
        params=params or None,
    )
    data = payload.get("data")
    return data if isinstance(data, dict) else {}


async def put_policy(
    client: OpenRouterClient, key: str, policy_id: str, body: dict[str, Any]
) -> dict[str, Any]:
    return await client.management(
        "PUT",
        f"{POLICY_BASE}/{quote(policy_id, safe='')}",
        key=key,
        json_body=body,
    )


async def post_policy(
    client: OpenRouterClient, key: str, body: dict[str, Any]
) -> dict[str, Any]:
    return await client.management("POST", POLICY_BASE, key=key, json_body=body)


async def delete_policy(
    client: OpenRouterClient, key: str, policy_id: str, workspace_id: str | None
) -> Any:
    params: dict[str, Any] = {}
    if workspace_id:
        params["workspace_id"] = workspace_id
    payload = await client.management(
        "DELETE",
        f"{POLICY_BASE}/{quote(policy_id, safe='')}",
        key=key,
        params=params or None,
    )
    return payload.get("data")


async def delete_legacy_guardrail(
    client: OpenRouterClient, key: str, guardrail_id: str
) -> Any:
    payload = await client.management(
        "DELETE",
        f"/guardrails/{quote(guardrail_id, safe='')}",
        key=key,
    )
    return payload.get("data")
