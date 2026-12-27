from __future__ import annotations

from typing import Any

from ..openrouter.client import OpenRouterClient
from ..openrouter.credits import fetch_credits
from .utils import require_management_key, to_float


class CreditsService:
    def __init__(self, client: OpenRouterClient) -> None:
        self._client = client

    async def get_credits(self) -> dict[str, Any]:
        key = require_management_key()
        data = await fetch_credits(self._client, key)
        total_credits = to_float(data.get("total_credits"))
        total_usage = to_float(data.get("total_usage"))
        balance = None
        if total_credits is not None and total_usage is not None:
            balance = total_credits - total_usage
        return {
            "total_credits": total_credits,
            "total_usage": total_usage,
            "balance": balance,
            "grant_credits": to_float(data.get("grant_credits")),
            "grant_usage": to_float(data.get("grant_usage")),
        }
