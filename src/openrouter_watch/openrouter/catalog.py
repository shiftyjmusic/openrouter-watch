from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..errors import NotFoundError, UpstreamError
from .client import API_BASE, FRONTEND_BASE, OpenRouterClient


async def fetch_catalog(client: OpenRouterClient) -> list[dict[str, Any]]:
    data = await client.get_optional_data(f"{FRONTEND_BASE}/catalog/catalog/models")
    if not isinstance(data, list):
        return []
    return [entry for entry in data if isinstance(entry, dict)]


async def fetch_official_models(client: OpenRouterClient) -> list[dict[str, Any]]:
    payload = await client.get_json(f"{API_BASE}/models")
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        return []
    return [entry for entry in data if isinstance(entry, dict)]


async def fetch_official_endpoints(
    client: OpenRouterClient, model_id: str
) -> dict[str, Any]:
    encoded = quote(model_id, safe="/:~")
    try:
        payload = await client.get_json(f"{API_BASE}/models/{encoded}/endpoints")
    except NotFoundError as exc:
        raise NotFoundError(
            "model_not_found",
            f"Model '{model_id}' was not found.",
            params={"model_id": model_id},
        ) from exc
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        raise UpstreamError(
            "invalid_response", "OpenRouter returned an invalid endpoints response."
        )
    return data
