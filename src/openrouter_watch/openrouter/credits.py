from __future__ import annotations

from typing import Any

from .client import OpenRouterClient


async def fetch_credits(client: OpenRouterClient, key: str) -> dict[str, Any]:
    payload = await client.management("GET", "/credits", key=key)
    data = payload.get("data")
    return data if isinstance(data, dict) else {}
