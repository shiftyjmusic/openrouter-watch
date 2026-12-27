from __future__ import annotations

from typing import Any
from urllib.parse import quote

from .client import OpenRouterClient


async def fetch_keys_payload(client: OpenRouterClient, key: str) -> dict[str, Any]:
    return await client.management(
        "GET",
        "/keys",
        key=key,
        params={"include_disabled": "false", "include_expired": "false", "limit": 100},
    )


async def patch_key_payload(
    client: OpenRouterClient, key: str, key_hash: str, body: dict[str, Any]
) -> dict[str, Any]:
    return await client.management(
        "PATCH",
        f"/keys/{quote(key_hash, safe='')}",
        key=key,
        json_body=body,
    )
