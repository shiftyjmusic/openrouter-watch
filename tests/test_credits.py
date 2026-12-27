from __future__ import annotations

import httpx
import pytest
import respx

from openrouter_watch.errors import MissingManagementKeyError
from openrouter_watch.openrouter.client import API_BASE, OpenRouterClient
from openrouter_watch.services.credits import CreditsService


async def test_credits_computes_balance(management_key: str) -> None:
    payload = {
        "data": {
            "total_credits": 18.0,
            "total_usage": 2.4705,
            "grant_credits": 0.0,
            "grant_usage": 0.0,
        }
    }
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/credits").mock(
            return_value=httpx.Response(200, json=payload)
        )
        client = OpenRouterClient()
        result = await CreditsService(client).get_credits()
        await client.aclose()

    assert result["total_credits"] == pytest.approx(18.0)
    assert result["total_usage"] == pytest.approx(2.4705)
    assert result["balance"] == pytest.approx(15.5295)
    assert result["grant_credits"] == pytest.approx(0.0)
    assert result["grant_usage"] == pytest.approx(0.0)


async def test_credits_require_management_key() -> None:
    client = OpenRouterClient()
    try:
        with pytest.raises(MissingManagementKeyError):
            await CreditsService(client).get_credits()
    finally:
        await client.aclose()
