from __future__ import annotations

import json

import httpx
import respx

from openrouter_watch.openrouter.client import API_BASE, OpenRouterClient
from openrouter_watch.services import create_services

POLICY_BASE = f"{API_BASE}/guardrails/policies/model-availability"
KEY_HASH = "hash-123"
WORKSPACE = "ws-test"


def _keys_payload() -> dict[str, object]:
    return {
        "data": [
            {
                "hash": KEY_HASH,
                "name": "Test Key",
                "workspace_id": WORKSPACE,
                "limit": 5,
            }
        ]
    }


async def test_overview_normalizes_policies(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(
            return_value=httpx.Response(200, json=_keys_payload())
        )
        mock.get(POLICY_BASE).mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "policy-1",
                            "name": "Deepseek v4.1 Flash Provider",
                            "config": {"allowed_providers": ["modelrun"]},
                            "api_key_count": 1,
                        },
                        {
                            "id": "policy-legacy",
                            "name": "Old Guardrail Model & provider access",
                            "is_legacy_mapped": True,
                            "legacy_guardrail_ids": ["legacy-1"],
                            "api_key_count": 1,
                        },
                    ]
                },
            )
        )
        mock.get(f"{POLICY_BASE}/policy-1").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "id": "policy-1",
                        "name": "Deepseek v4.1 Flash Provider",
                        "config": {"allowed_providers": ["modelrun"]},
                        "api_key_hashes": [KEY_HASH],
                        "member_ids": [],
                        "reference": "policy",
                    }
                },
            )
        )
        mock.get(f"{POLICY_BASE}/policy-legacy").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "id": "policy-legacy",
                        "name": "Old Guardrail Model & provider access",
                        "config": {"allowed_providers": ["anyscale"]},
                        "api_key_hashes": [KEY_HASH],
                        "member_ids": [],
                        "reference": "legacy_mapping",
                    }
                },
            )
        )
        client = OpenRouterClient()
        services = create_services(client)
        result = await services.policies.overview()
        await client.aclose()

    assert result["workspace_id"] == WORKSPACE
    assert result["keys_error"] is None
    assert result["warnings"] == []
    assert len(result["keys"]) == 1
    assert len(result["policies"]) == 2

    first = result["policies"][0]
    assert first["id"] == "policy-1"
    assert first["allowed_providers"] == ["modelrun"]
    assert first["api_key_hashes"] == [KEY_HASH]
    assert first["is_legacy_mapped"] is False

    second = result["policies"][1]
    assert second["id"] == "policy-legacy"
    assert second["allowed_providers"] == ["anyscale"]
    assert second["is_legacy_mapped"] is True
    assert second["legacy_guardrail_ids"] == ["legacy-1"]


async def test_apply_updates_existing_policy(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(
            return_value=httpx.Response(200, json=_keys_payload())
        )
        mock.get(f"{POLICY_BASE}/policy-1").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "id": "policy-1",
                        "name": "Deepseek v4.1 Flash Provider",
                        "config": {
                            "allowed_providers": ["modelrun"],
                            "enforce_zdr_openai": True,
                        },
                        "member_ids": ["user-1"],
                        "reference": "policy",
                    }
                },
            )
        )
        put_route = mock.put(f"{POLICY_BASE}/policy-1").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "id": "policy-1",
                        "name": "Deepseek v4.1 Flash Provider",
                    }
                },
            )
        )
        client = OpenRouterClient()
        services = create_services(client)
        result = await services.policies.apply(
            policy_id="policy-1",
            allowed_providers=["modelrun", "anyscale", "modelrun"],
            key_hashes=[KEY_HASH, KEY_HASH],
        )
        await client.aclose()

    assert result["created"] is False
    assert result["migrated_from_legacy"] is False
    assert result["policy"]["id"] == "policy-1"
    assert result["policy"]["allowed_providers"] == ["modelrun", "anyscale"]
    assert result["assigned_count"] == 1
    assert result["assigned_key_hashes"] == [KEY_HASH]

    body = json.loads(put_route.calls[0].request.content)
    assert body["config"]["allowed_providers"] == ["modelrun", "anyscale"]
    assert body["config"]["enforce_zdr_openai"] is True
    assert body["api_key_hashes"] == [KEY_HASH]
    assert body["member_ids"] == ["user-1"]
    assert body["workspace_id"] == WORKSPACE


async def test_apply_creates_new_policy(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(
            return_value=httpx.Response(200, json=_keys_payload())
        )
        mock.get(POLICY_BASE).mock(return_value=httpx.Response(200, json={"data": []}))
        post_route = mock.post(POLICY_BASE).mock(
            return_value=httpx.Response(
                201,
                json={
                    "data": {
                        "id": "policy-new",
                        "name": "My New Policy",
                    }
                },
            )
        )
        client = OpenRouterClient()
        services = create_services(client)
        result = await services.policies.apply(
            name="My New Policy",
            allowed_providers=["modelrun"],
            key_hashes=[KEY_HASH],
        )
        await client.aclose()

    assert result["created"] is True
    assert result["migrated_from_legacy"] is False
    assert result["policy"] == {
        "id": "policy-new",
        "name": "My New Policy",
        "allowed_providers": ["modelrun"],
        "api_key_hashes": [KEY_HASH],
    }
    body = json.loads(post_route.calls[0].request.content)
    assert body == {
        "name": "My New Policy",
        "policy_type": "model_availability",
        "config": {"allowed_providers": ["modelrun"]},
        "api_key_hashes": [KEY_HASH],
        "workspace_id": WORKSPACE,
    }


async def test_apply_migrates_legacy_guardrail(management_key: str) -> None:
    legacy_item = {
        "id": "policy-legacy",
        "name": "Old Guardrail Model & provider access",
        "is_legacy_mapped": True,
        "legacy_guardrail_ids": ["legacy-1"],
        "api_key_count": 1,
    }
    legacy_detail = {
        "data": {
            "id": "policy-legacy",
            "name": "Old Guardrail Model & provider access",
            "config": {"allowed_providers": ["anyscale"]},
            "api_key_hashes": [KEY_HASH],
            "member_ids": [],
            "reference": "legacy_mapping",
        }
    }

    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(
            return_value=httpx.Response(200, json=_keys_payload())
        )
        mock.get(f"{POLICY_BASE}/policy-legacy").mock(
            return_value=httpx.Response(200, json=legacy_detail)
        )
        mock.get(POLICY_BASE).mock(
            return_value=httpx.Response(200, json={"data": [legacy_item]})
        )
        delete_route = mock.delete(f"{API_BASE}/guardrails/legacy-1").mock(
            return_value=httpx.Response(200, json={"deleted": True})
        )
        post_route = mock.post(POLICY_BASE).mock(
            return_value=httpx.Response(
                201,
                json={
                    "data": {
                        "id": "policy-new",
                        "name": "Old Guardrail",
                    }
                },
            )
        )
        client = OpenRouterClient()
        services = create_services(client)
        result = await services.policies.apply(
            policy_id="policy-legacy",
            allowed_providers=["modelrun"],
            key_hashes=[KEY_HASH],
        )
        await client.aclose()

    assert result["created"] is True
    assert result["migrated_from_legacy"] is True
    assert result["policy"]["id"] == "policy-new"
    assert result["policy"]["name"] == "Old Guardrail"
    assert delete_route.called
    post_body = json.loads(post_route.calls[0].request.content)
    assert post_body["name"] == "Old Guardrail"
    assert post_body["config"]["allowed_providers"] == ["modelrun"]


async def test_delete_policy_and_legacy_mapping(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(
            return_value=httpx.Response(200, json=_keys_payload())
        )
        mock.get(POLICY_BASE).mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "policy-1",
                            "name": "Policy",
                            "config": {"allowed_providers": ["modelrun"]},
                        }
                    ]
                },
            )
        )
        mock.get(f"{POLICY_BASE}/policy-1").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "id": "policy-1",
                        "name": "Policy",
                        "config": {"allowed_providers": ["modelrun"]},
                        "reference": "policy",
                    }
                },
            )
        )
        delete_route = mock.delete(f"{POLICY_BASE}/policy-1").mock(
            return_value=httpx.Response(200, json={"data": True})
        )
        client = OpenRouterClient()
        services = create_services(client)
        result = await services.policies.delete("policy-1")
        await client.aclose()

    assert result == {"deleted": True, "legacy_guardrails_deleted": []}
    assert delete_route.called
