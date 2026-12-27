from __future__ import annotations

import json

import httpx
import pytest
import respx

from openrouter_watch.errors import ValidationError
from openrouter_watch.openrouter.client import API_BASE, OpenRouterClient
from openrouter_watch.services.keys import KeysService

KEY_HASH = "hash-123"


async def test_list_keys_and_workspace_resolution(management_key: str) -> None:
    payload = {
        "data": [
            {
                "hash": KEY_HASH,
                "name": "Test Key",
                "label": "dev",
                "limit": 5,
                "limit_reset": "monthly",
                "usage": 1.25,
                "workspace_id": "ws-a",
                "include_byok_in_limit": True,
                "unknown_field": "ignored",
            },
            {
                "hash": "hash-456",
                "name": "Second Key",
                "workspace_id": "ws-a",
            },
            {
                "hash": "hash-789",
                "name": "Other Workspace Key",
                "workspace_id": "ws-b",
            },
        ]
    }
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(return_value=httpx.Response(200, json=payload))
        client = OpenRouterClient()
        service = KeysService(client)
        keys = await service.list_keys()
        workspace_id = await service.resolve_workspace_id(keys)
        await client.aclose()

    assert len(keys) == 3
    assert keys[0]["hash"] == KEY_HASH
    assert keys[0]["limit"] == 5
    assert keys[0]["label"] == "dev"
    assert "unknown_field" not in keys[0]
    assert workspace_id == "ws-a"


async def test_update_key_limit_sends_only_provided_fields(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        route = mock.patch(f"{API_BASE}/keys/{KEY_HASH}").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "hash": KEY_HASH,
                        "name": "Test Key",
                        "limit": 5,
                        "limit_reset": "monthly",
                        "include_byok_in_limit": True,
                    }
                },
            )
        )
        client = OpenRouterClient()
        service = KeysService(client)
        result = await service.update_key_limit(
            KEY_HASH, limit=5, limit_reset="monthly", include_byok_in_limit=True
        )
        await client.aclose()

    request_body = json.loads(route.calls[0].request.content)
    assert request_body == {
        "limit": 5.0,
        "limit_reset": "monthly",
        "include_byok_in_limit": True,
    }
    assert result["key"] == {
        "hash": KEY_HASH,
        "name": "Test Key",
        "limit": 5,
        "limit_reset": "monthly",
        "include_byok_in_limit": True,
    }


async def test_update_key_limit_can_clear_limit(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        route = mock.patch(f"{API_BASE}/keys/{KEY_HASH}").mock(
            return_value=httpx.Response(200, json={"data": {"hash": KEY_HASH, "limit": None}})
        )
        client = OpenRouterClient()
        service = KeysService(client)
        await service.update_key_limit(KEY_HASH, limit=None, limit_reset=None)
        await client.aclose()

    assert json.loads(route.calls[0].request.content) == {
        "limit": None,
        "limit_reset": None,
    }


async def test_update_key_limit_validation(management_key: str) -> None:
    client = OpenRouterClient()
    service = KeysService(client)
    try:
        with pytest.raises(ValidationError) as exc:
            await service.update_key_limit(KEY_HASH)
        assert exc.value.code == "key_update_empty"

        with pytest.raises(ValidationError) as exc:
            await service.update_key_limit(KEY_HASH, limit=-1)
        assert exc.value.code == "key_limit_invalid"

        with pytest.raises(ValidationError) as exc:
            await service.update_key_limit(KEY_HASH, limit_reset="yearly")
        assert exc.value.code == "key_reset_invalid"

        with pytest.raises(ValidationError) as exc:
            await service.update_key_limit(KEY_HASH, include_byok_in_limit="yes")
        assert exc.value.code == "key_include_byok_invalid"
    finally:
        await client.aclose()
