from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from typer.testing import CliRunner

from openrouter_watch.cli import app
from openrouter_watch.defaults import DEFAULT_QUICKSTARTS
from openrouter_watch.openrouter.client import API_BASE, FRONTEND_BASE

runner = CliRunner()
FIXTURES = Path(__file__).parent / "fixtures"
POLICY_BASE = f"{API_BASE}/guardrails/policies/model-availability"
KEY_HASH = "hash-11111111111111111111111111111111"
KEY_HASH_2 = "hash-22222222222222222222222222222222"


def _json(result: Any) -> dict[str, Any]:
    payload: dict[str, Any] = json.loads(result.output)
    return payload


def _catalog_payload() -> dict[str, Any]:
    return json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))


def _mock_overview(
    mock: respx.MockRouter,
    *,
    policies: list[dict[str, Any]] | None = None,
    keys: list[dict[str, Any]] | None = None,
) -> None:
    policy_list = policies if policies is not None else []
    key_list = keys if keys is not None else []
    mock.get(f"{API_BASE}/keys").mock(
        return_value=httpx.Response(200, json={"data": key_list})
    )
    mock.get(POLICY_BASE).mock(
        return_value=httpx.Response(200, json={"data": policy_list})
    )
    for policy in policy_list:
        detail = {
            "id": policy["id"],
            "name": policy["name"],
            "config": {"allowed_providers": policy.get("allowed_providers", [])},
            "api_key_hashes": policy.get("api_key_hashes", []),
            "member_ids": [],
            "reference": policy.get("reference", "policy"),
        }
        mock.get(f"{POLICY_BASE}/{policy['id']}").mock(
            return_value=httpx.Response(200, json={"data": detail})
        )


def _keys_payload() -> list[dict[str, Any]]:
    return [
        {
            "hash": KEY_HASH,
            "name": "Key One",
            "label": "primary",
            "limit": 5,
            "limit_reset": "monthly",
            "workspace_id": "ws-1",
        },
        {
            "hash": KEY_HASH_2,
            "name": "Key Two",
            "limit": None,
            "limit_reset": None,
            "workspace_id": "ws-1",
        },
    ]


def test_version_option() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "openrouter-watch 2.0.3" in result.output


def test_models_search_json() -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{FRONTEND_BASE}/catalog/catalog/models").mock(
            return_value=httpx.Response(200, json=_catalog_payload())
        )
        result = runner.invoke(app, ["models", "search", "eleven", "--json"])
    assert result.exit_code == 0
    payload = _json(result)
    assert payload["ok"] is True
    assert payload["data"]["total"] == 1
    assert payload["data"]["items"][0]["id"] == "elevenlabs/eleven-v4"


def test_providers_json_and_sort() -> None:
    endpoints = {
        "data": {
            "id": "deepseek/deepseek-v4.1-flash-1214",
            "name": "DeepSeek: DeepSeek V4.1 Flash 1214",
            "endpoints": [
                {
                    "provider_name": "ModelRun",
                    "tag": "modelrun/fp4",
                    "pricing": {"prompt": "0.000000035", "completion": "0.00000022"},
                    "quantization": "fp4",
                    "supported_parameters": ["tools"],
                    "status": 0,
                }
            ],
        }
    }
    stats = [
        {
            "id": "ep-modelrun",
            "provider_slug": "modelrun/fp4",
            "provider_permaslug": "modelrun",
            "provider_display_name": "ModelRun",
            "display_pricing": [
                {
                    "sku_label": "Input Price",
                    "price": "0.000000035",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
                {
                    "sku_label": "Output Price",
                    "price": "0.00000022",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
            ],
            "stats": {"p50_throughput": 110, "p50_latency": 700},
            "status": 0,
        }
    ]
    effective = {
        "weightedInputPrice": 0.00324,
        "providerSummaries": [
            {
                "endpointId": "ep-modelrun",
                "providerName": "ModelRun",
                "providerSlug": "modelrun",
                "effectiveInputPrice": 0.00324,
                "effectiveOutputPrice": 0.22,
                "cacheHitRate": 0.93,
                "totalTokens": 1000,
            }
        ],
    }
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{FRONTEND_BASE}/catalog/catalog/models").mock(
            return_value=httpx.Response(200, json=_catalog_payload())
        )
        mock.get(f"{FRONTEND_BASE}/stats/effective-pricing").mock(
            return_value=httpx.Response(200, json={"data": effective})
        )
        mock.get(f"{FRONTEND_BASE}/stats/endpoint").mock(
            return_value=httpx.Response(200, json={"data": stats})
        )
        mock.get(f"{FRONTEND_BASE}/stats/listed-pricing").mock(
            return_value=httpx.Response(200, json={"data": {"series": []}})
        )
        mock.get(
            f"{API_BASE}/models/deepseek/deepseek-v4.1-flash-1214/endpoints"
        ).mock(return_value=httpx.Response(200, json=endpoints))
        result = runner.invoke(
            app,
            [
                "providers",
                "deepseek/deepseek-v4.1-flash-1214",
                "--sort",
                "effective-output",
                "--json",
            ],
        )
    assert result.exit_code == 0
    payload = _json(result)
    assert payload["ok"] is True
    assert payload["data"]["providers"][0]["provider_name"] == "ModelRun"
    assert payload["data"]["summary"]["cheapest_input"]["provider_name"] == "ModelRun"


def test_credits_json_missing_key() -> None:
    result = runner.invoke(app, ["credits", "--json"])
    assert result.exit_code == 3
    payload = _json(result)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "management_key_missing"


def test_credits_json_success(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/credits").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "total_credits": 18.0,
                        "total_usage": 2.5,
                        "grant_credits": 0,
                        "grant_usage": 0,
                    }
                },
            )
        )
        result = runner.invoke(app, ["credits", "--json"])
    assert result.exit_code == 0
    payload = _json(result)
    assert payload["ok"] is True
    assert payload["data"]["balance"] == pytest.approx(15.5)


def test_policies_apply_dry_run_and_yes(management_key: str) -> None:
    policy = {
        "id": "policy-1",
        "name": "Deepseek v4.1 Flash Provider",
        "allowed_providers": ["stepfun"],
        "api_key_hashes": [KEY_HASH],
        "reference": "policy",
    }
    with respx.mock(assert_all_called=False) as mock:
        _mock_overview(mock, policies=[policy], keys=_keys_payload())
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
        dry = runner.invoke(
            app,
            [
                "policies",
                "apply",
                "--policy",
                "policy-1",
                "--providers",
                "fireworks,modelrun",
                "--keys",
                "Key One",
                "--dry-run",
                "--json",
            ],
        )
        assert dry.exit_code == 0
        dry_payload = _json(dry)
        assert dry_payload["ok"] is True
        assert dry_payload["data"]["dry_run"] is True
        assert dry_payload["data"]["mode"] == "update"
        assert dry_payload["data"]["added_providers"] == ["fireworks", "modelrun"]
        assert dry_payload["data"]["removed_providers"] == ["stepfun"]
        assert dry_payload["data"]["key_hashes"] == [KEY_HASH]
        assert not put_route.called

        applied = runner.invoke(
            app,
            [
                "policies",
                "apply",
                "--policy",
                "policy-1",
                "--providers",
                "fireworks,modelrun",
                "--keys",
                "Key One",
                "--yes",
                "--json",
            ],
        )
        assert applied.exit_code == 0
        applied_payload = _json(applied)
        assert applied_payload["ok"] is True
        assert put_route.called
        body = json.loads(put_route.calls[0].request.content)
        assert body["config"]["allowed_providers"] == ["fireworks", "modelrun"]
        assert body["api_key_hashes"] == [KEY_HASH]


def test_policies_apply_requires_confirmation() -> None:
    result = runner.invoke(
        app,
        [
            "policies",
            "apply",
            "--policy",
            "policy-1",
            "--providers",
            "fireworks",
            "--keys",
            "Key One",
            "--json",
        ],
    )
    assert result.exit_code == 2
    payload = _json(result)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "confirmation_required"


def test_policies_apply_read_only_forbidden(management_key: str) -> None:
    policy = {
        "id": "policy-1",
        "name": "Policy",
        "allowed_providers": ["stepfun"],
        "api_key_hashes": [KEY_HASH],
        "reference": "policy",
    }
    with respx.mock(assert_all_called=False) as mock:
        _mock_overview(mock, policies=[policy], keys=_keys_payload())
        mock.put(f"{POLICY_BASE}/policy-1").mock(
            return_value=httpx.Response(403, json={"error": {"message": "Forbidden"}})
        )
        result = runner.invoke(
            app,
            [
                "policies",
                "apply",
                "--policy",
                "policy-1",
                "--providers",
                "fireworks",
                "--keys",
                "Key One",
                "--yes",
                "--json",
            ],
        )
    assert result.exit_code == 3
    payload = _json(result)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "management_forbidden"


def test_policies_delete_requires_confirmation() -> None:
    result = runner.invoke(app, ["policies", "delete", "policy-1", "--json"])
    assert result.exit_code == 2
    payload = _json(result)
    assert payload["error"]["code"] == "confirmation_required"


def test_keys_set_limit_dry_run_and_yes(management_key: str) -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{API_BASE}/keys").mock(
            return_value=httpx.Response(200, json={"data": _keys_payload()})
        )
        patch_route = mock.patch(f"{API_BASE}/keys/{KEY_HASH}").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": {
                        "hash": KEY_HASH,
                        "name": "Key One",
                        "limit": 2.5,
                        "limit_reset": "monthly",
                    }
                },
            )
        )
        dry = runner.invoke(
            app,
            [
                "keys",
                "set-limit",
                "Key One",
                "--limit",
                "2.5",
                "--reset",
                "monthly",
                "--dry-run",
                "--json",
            ],
        )
        assert dry.exit_code == 0
        dry_payload = _json(dry)
        assert dry_payload["ok"] is True
        assert dry_payload["data"]["dry_run"] is True
        assert dry_payload["data"]["update"] == {"limit": 2.5, "limit_reset": "monthly"}
        assert not patch_route.called

        applied = runner.invoke(
            app,
            [
                "keys",
                "set-limit",
                "Key One",
                "--limit",
                "2.5",
                "--reset",
                "monthly",
                "--yes",
                "--json",
            ],
        )
        assert applied.exit_code == 0
        applied_payload = _json(applied)
        assert applied_payload["ok"] is True
        assert patch_route.called
        body = json.loads(patch_route.calls[0].request.content)
        assert body == {"limit": 2.5, "limit_reset": "monthly"}


def test_keys_set_limit_invalid_value() -> None:
    result = runner.invoke(
        app,
        ["keys", "set-limit", "Key One", "--limit", "not-a-number", "--dry-run", "--json"],
    )
    assert result.exit_code == 2
    payload = _json(result)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "key_limit_invalid"


def test_quickstarts_cli_roundtrip() -> None:
    listed = runner.invoke(app, ["quickstarts", "list", "--json"])
    assert listed.exit_code == 0
    assert _json(listed)["data"]["customized"] is False

    added = runner.invoke(
        app,
        ["quickstarts", "add", "elevenlabs/eleven-v4", "--label", "Eleven", "--json"],
    )
    assert added.exit_code == 0
    added_items = _json(added)["data"]["items"]
    assert added_items[-1] == {"modelId": "elevenlabs/eleven-v4", "label": "Eleven"}

    duplicate = runner.invoke(
        app, ["quickstarts", "add", "elevenlabs/eleven-v4", "--json"]
    )
    assert duplicate.exit_code == 2
    assert _json(duplicate)["error"]["code"] == "quickstart_exists"

    removed = runner.invoke(
        app, ["quickstarts", "remove", "elevenlabs/eleven-v4", "--json"]
    )
    assert removed.exit_code == 0
    assert len(_json(removed)["data"]["items"]) == len(DEFAULT_QUICKSTARTS)

    missing = runner.invoke(app, ["quickstarts", "remove", "no/such-model", "--json"])
    assert missing.exit_code == 4
    assert _json(missing)["error"]["code"] == "quickstart_not_found"

    reset = runner.invoke(app, ["quickstarts", "reset", "--json"])
    assert reset.exit_code == 0
    assert _json(reset)["data"]["customized"] is False


def test_auth_status_json(management_key: str) -> None:
    result = runner.invoke(app, ["auth", "status", "--json"])
    assert result.exit_code == 0
    payload = _json(result)
    assert payload["ok"] is True
    assert payload["data"]["configured"] is True
    assert payload["data"]["storage"] == "file"
    assert payload["data"]["masked"] == "sk-or-v…3456"
