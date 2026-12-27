from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from openrouter_watch.openrouter.client import API_BASE, FRONTEND_BASE, OpenRouterClient
from openrouter_watch.services.catalog import CatalogService
from openrouter_watch.services.pricing import PricingService, _value_leaders

FIXTURES = Path(__file__).parent / "fixtures"


def _catalog_payload() -> dict[str, Any]:
    return json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))


def _mock_frontend(mock: respx.MockRouter, *, effective: Any, stats: Any, listed: Any) -> None:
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
        return_value=httpx.Response(200, json={"data": listed})
    )


async def test_analyze_merges_effective_prices_and_provider_data() -> None:
    endpoints = {
        "data": {
            "id": "deepseek/deepseek-v4.1-flash-1214",
            "name": "DeepSeek: DeepSeek V4.1 Flash 1214",
            "endpoints": [
                {
                    "provider_name": "ModelRun",
                    "tag": "modelrun/fp4",
                    "pricing": {
                        "prompt": "0.000000035",
                        "completion": "0.00000022",
                        "input_cache_read": "0.000000001",
                        "discount": 0,
                    },
                    "quantization": "fp4",
                    "supported_parameters": ["tools"],
                    "context_length": 1048576,
                    "max_completion_tokens": 131072,
                    "uptime_last_5m": 100,
                    "uptime_last_30m": 100,
                    "uptime_last_1d": 100,
                    "status": 0,
                },
                {
                    "provider_name": "Anyscale",
                    "tag": "anyscale",
                    "pricing": {
                        "prompt": "0.00000009",
                        "completion": "0.00000036",
                        "input_cache_read": "0.0000000018",
                        "discount": 0,
                    },
                    "quantization": "unknown",
                    "supported_parameters": ["tools", "reasoning"],
                    "context_length": 1048576,
                    "uptime_last_5m": 99,
                    "uptime_last_30m": 99,
                    "uptime_last_1d": 99,
                    "status": 0,
                },
            ],
        }
    }
    stats = [
        {
            "id": "ep-modelrun",
            "provider_slug": "modelrun/fp4",
            "provider_permaslug": "modelrun",
            "provider_display_name": "ModelRun",
            "context_length": 1048576,
            "max_completion_tokens": 131072,
            "quantization": "unknown",
            "is_zdr": True,
            "supported_parameters": ["tools"],
            "display_pricing": [
                {
                    "kind": "token",
                    "sku_label": "Input Price",
                    "price": "0.000000035",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
                {
                    "kind": "token",
                    "sku_label": "Output Price",
                    "price": "0.00000022",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
                {
                    "kind": "token",
                    "sku_label": "Cache Read Price",
                    "price": "0.000000001",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
            ],
            "stats": {
                "p50_throughput": 114,
                "p50_latency": 723,
                "mean_latency": 900,
                "request_count": 1000,
                "window_minutes": 30,
            },
            "status": 0,
        },
        {
            "id": "ep-anyscale",
            "provider_slug": "anyscale",
            "provider_permaslug": "anyscale",
            "provider_display_name": "Anyscale",
            "display_pricing": [
                {
                    "sku_label": "Input Price",
                    "price": "0.00000009",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
                {
                    "sku_label": "Output Price",
                    "price": "0.00000036",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
                {
                    "sku_label": "Cache Read Price",
                    "price": "0.0000000018",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M tokens",
                },
            ],
            "stats": {
                "p50_throughput": 50,
                "p50_latency": 400,
                "mean_latency": 500,
                "request_count": 50,
                "window_minutes": 30,
            },
            "status": 0,
        },
    ]
    effective = {
        "weightedInputPrice": 0.0084,
        "weightedOutputPrice": 0.58,
        "weightedCacheHitRate": 0.959,
        "providerSummaries": [
            {
                "endpointId": "ep-modelrun",
                "providerName": "ModelRun",
                "providerSlug": "modelrun",
                "effectiveInputPrice": 0.00324,
                "effectiveOutputPrice": 0.22,
                "cacheHitRate": 0.934,
                "totalTokens": 6789,
            },
            {
                "endpointId": "ep-anyscale",
                "providerName": "Anyscale",
                "providerSlug": "anyscale",
                "effectiveInputPrice": 0.0033,
                "effectiveOutputPrice": 0.2187,
                "cacheHitRate": 0.959,
                "totalTokens": 273,
            },
        ],
    }
    listed = {
        "series": [
            {
                "endpointId": "ep-modelrun",
                "providerName": "ModelRun",
                "input": [
                    {"at": "2026-12-01T00:00:00Z", "value": 0.035},
                    {"at": "2026-12-16T18:50:31Z", "value": 0.035},
                ],
                "output": [
                    {"at": "2026-12-01T00:00:00Z", "value": 0.32},
                    {"at": "2026-12-16T18:50:31Z", "value": 0.22},
                ],
                "cacheRead": [],
            }
        ]
    }

    with respx.mock(assert_all_called=False) as mock:
        _mock_frontend(mock, effective=effective, stats=stats, listed=listed)
        mock.get(
            f"{API_BASE}/models/deepseek/deepseek-v4.1-flash-1214/endpoints"
        ).mock(return_value=httpx.Response(200, json=endpoints))
        client = OpenRouterClient()
        catalog = CatalogService(client)
        result = await PricingService(client, catalog).analyze(
            "deepseek/deepseek-v4.1-flash-1214"
        )
        await client.aclose()

    assert result["model"]["id"] == "deepseek/deepseek-v4.1-flash-1214"
    assert result["model"]["canonical_slug"] == "deepseek/deepseek-v4.1-flash-20261214"
    assert result["model"]["input_modalities"] == ["text", "image"]
    assert result["model"]["output_modalities"] == ["text"]
    assert result["model"]["context_length"] == 1048576
    assert result["warnings"] == []

    summary = result["summary"]
    assert summary["weighted_input_price"] == pytest.approx(0.0084)
    assert summary["weighted_output_price"] == pytest.approx(0.58)
    assert summary["weighted_cache_hit_rate"] == pytest.approx(0.959)
    assert summary["endpoint_count"] == 2
    assert summary["effective_count"] == 2
    assert summary["provider_count"] == 2
    assert summary["total_tokens"] == pytest.approx(7062.0)
    assert summary["cheapest_input"]["provider_name"] == "ModelRun"
    assert summary["cheapest_input"]["value"] == pytest.approx(0.00324)
    assert summary["cheapest_output"]["provider_name"] == "Anyscale"
    assert summary["cheapest_output"]["value"] == pytest.approx(0.2187)
    assert [leader["provider_name"] for leader in summary["value_leaders"]] == [
        "ModelRun",
        "Anyscale",
    ]
    assert summary["value_leaders"][0]["rank"] == 1
    assert summary["value_leaders"][0]["score"] == pytest.approx(100.0)
    assert summary["value_leaders"][0]["effective_input"] == pytest.approx(0.00324)
    assert summary["value_leaders"][0]["effective_output"] == pytest.approx(0.22)
    assert summary["value_leaders"][0]["throughput"] == pytest.approx(114.0)
    assert summary["value_leaders"][0]["cache_hit_rate"] == pytest.approx(0.934)
    assert summary["value_leaders"][0]["cache_read_price"] == pytest.approx(0.001)
    assert summary["value_leaders"][0]["cache_savings"] == pytest.approx(
        0.934 * (1 - 0.001 / 0.035), abs=1e-4
    )
    assert summary["value_leaders"][1]["rank"] == 2
    assert 0 < summary["value_leaders"][1]["score"] < 100

    providers = result["providers"]
    assert [row["provider_name"] for row in providers] == ["ModelRun", "Anyscale"]

    modelrun = providers[0]
    assert modelrun["provider_slug"] == "modelrun"
    assert modelrun["endpoint_tag"] == "modelrun/fp4"
    assert modelrun["endpoint_id"] == "ep-modelrun"
    assert modelrun["quantization"] == "fp4"
    assert modelrun["zdr"] is True
    assert modelrun["supports_tools"] is True
    assert modelrun["pricing"]["input"] == pytest.approx(0.035)
    assert modelrun["pricing"]["output"] == pytest.approx(0.22)
    assert modelrun["pricing"]["cache_read"] == pytest.approx(0.001)
    assert modelrun["pricing"]["cache_write"] is None
    assert modelrun["pricing"]["unit"] == "/M tokens"
    assert modelrun["pricing"]["label"] is None
    assert modelrun["effective"]["input"] == pytest.approx(0.00324)
    assert modelrun["effective"]["output"] == pytest.approx(0.22)
    assert modelrun["effective"]["cache_hit_rate"] == pytest.approx(0.934)
    assert modelrun["effective"]["total_tokens"] == pytest.approx(6789.0)
    assert modelrun["performance"]["throughput"] == pytest.approx(114.0)
    assert modelrun["performance"]["latency"] == pytest.approx(723.0)
    assert modelrun["performance"]["mean_latency"] == pytest.approx(900.0)
    assert modelrun["performance"]["request_count"] == pytest.approx(1000.0)
    assert modelrun["performance"]["window_minutes"] == 30
    assert modelrun["uptime"]["last_5m"] == pytest.approx(100.0)
    assert modelrun["last_price_change"] == {
        "field": "output",
        "at": "2026-12-16T18:50:31Z",
        "from": 0.32,
        "to": 0.22,
    }

    anyscale = providers[1]
    assert anyscale["provider_slug"] == "anyscale"
    assert anyscale["endpoint_tag"] == "anyscale"
    assert anyscale["quantization"] is None
    assert anyscale["zdr"] is False
    assert anyscale["pricing"]["input"] == pytest.approx(0.09)
    assert anyscale["pricing"]["output"] == pytest.approx(0.36)
    assert anyscale["effective"]["output"] == pytest.approx(0.2187)


def test_value_leaders_use_best_endpoint_per_provider_and_skip_incomplete_rows() -> None:
    def row(
        name: str,
        slug: str,
        endpoint_id: str,
        eff_in: float | None,
        eff_out: float | None,
        throughput: float | None,
        cache: float | None,
    ) -> dict[str, Any]:
        return {
            "provider_name": name,
            "provider_slug": slug,
            "endpoint_id": endpoint_id,
            "endpoint_tag": slug,
            "effective": {
                "input": eff_in,
                "output": eff_out,
                "cache_hit_rate": cache,
            },
            "performance": {"throughput": throughput},
        }

    leaders = _value_leaders(
        [
            row("Alpha", "alpha", "e1", 0.002, 0.20, 100, 0.95),
            row("Alpha", "alpha", "e2", 0.004, 0.22, 80, 0.94),
            row("Beta", "beta", "e3", 0.003, 0.21, 180, 0.96),
            row("Gamma", "gamma", "e4", 0.0025, 0.25, 150, 0.97),
            row("Delta", "delta", "e5", 0.004, 0.24, 140, 0.96),
            row("Incomplete", "incomplete", "e6", 0.001, 0.10, None, 0.99),
        ]
    )

    assert [leader["provider_name"] for leader in leaders] == ["Beta", "Gamma", "Alpha"]
    assert [leader["rank"] for leader in leaders] == [1, 2, 3]
    assert leaders[0]["score"] == pytest.approx(100.0)
    assert leaders[2]["endpoint_id"] == "e1"
    assert "Incomplete" not in [leader["provider_name"] for leader in leaders]


async def test_analyze_supports_non_token_unit_pricing() -> None:
    endpoints = {
        "data": {
            "id": "elevenlabs/eleven-v4",
            "name": "ElevenLabs: Eleven v4",
            "endpoints": [
                {
                    "provider_name": "ElevenLabs",
                    "tag": "elevenlabs",
                    "pricing": {"prompt": "0.00008", "completion": "0"},
                    "quantization": "unknown",
                    "supported_parameters": [],
                    "latency_last_30m": 761,
                    "status": 0,
                }
            ],
        }
    }
    stats = [
        {
            "id": "ep-eleven",
            "provider_slug": "elevenlabs",
            "provider_permaslug": "elevenlabs",
            "provider_display_name": "ElevenLabs",
            "display_pricing": [
                {
                    "kind": "unit",
                    "sku_label": "Characters",
                    "price": "0.00008",
                    "displayMultiplier": 1000000,
                    "unitLabel": "/M characters",
                }
            ],
            "supported_parameters": [],
            "status": 0,
        }
    ]
    effective = {
        "providerSummaries": [
            {
                "endpointId": "ep-eleven",
                "providerName": "ElevenLabs",
                "providerSlug": "elevenlabs",
                "effectiveInputPrice": 80,
                "effectiveOutputPrice": None,
                "cacheHitRate": 0,
                "totalTokens": 83426,
            }
        ]
    }

    with respx.mock(assert_all_called=False) as mock:
        _mock_frontend(mock, effective=effective, stats=stats, listed={"series": []})
        mock.get(f"{API_BASE}/models/elevenlabs/eleven-v4/endpoints").mock(
            return_value=httpx.Response(200, json=endpoints)
        )
        client = OpenRouterClient()
        catalog = CatalogService(client)
        result = await PricingService(client, catalog).analyze("elevenlabs/eleven-v4")
        await client.aclose()

    assert result["model"]["output_modalities"] == ["speech"]
    row = result["providers"][0]
    assert row["provider_name"] == "ElevenLabs"
    assert row["pricing"]["input"] == pytest.approx(80.0)
    assert row["pricing"]["output"] is None
    assert row["pricing"]["unit"] == "/M characters"
    assert row["pricing"]["label"] == "Characters"
    assert row["effective"]["input"] == pytest.approx(80.0)
    assert row["effective"]["output"] is None
    assert row["performance"]["latency"] == pytest.approx(761.0)
    assert result["summary"]["value_leaders"] == []


async def test_analyze_emits_warnings_when_stats_are_unavailable() -> None:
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

    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{FRONTEND_BASE}/catalog/catalog/models").mock(
            return_value=httpx.Response(200, json=_catalog_payload())
        )
        mock.get(f"{FRONTEND_BASE}/stats/effective-pricing").mock(
            return_value=httpx.Response(503)
        )
        mock.get(f"{FRONTEND_BASE}/stats/endpoint").mock(return_value=httpx.Response(503))
        mock.get(f"{FRONTEND_BASE}/stats/listed-pricing").mock(
            return_value=httpx.Response(503)
        )
        mock.get(
            f"{API_BASE}/models/deepseek/deepseek-v4.1-flash-1214/endpoints"
        ).mock(return_value=httpx.Response(200, json=endpoints))
        client = OpenRouterClient()
        catalog = CatalogService(client)
        result = await PricingService(client, catalog).analyze(
            "deepseek/deepseek-v4.1-flash-1214"
        )
        await client.aclose()

    warning_codes = {warning["code"] for warning in result["warnings"]}
    assert warning_codes == {"effective_unavailable", "stats_unavailable"}
    assert len(result["providers"]) == 1
    row = result["providers"][0]
    assert row["effective"] is None
    assert row["pricing"]["input"] == pytest.approx(0.035)
    assert row["pricing"]["output"] == pytest.approx(0.22)
    assert row["pricing"]["unit"] == "/M tokens"
    assert result["summary"]["value_leaders"] == []


async def test_analyze_resolves_alias_and_fetches_target_endpoints() -> None:
    target_id = "openai/gpt-6.2-sol"
    endpoints = {
        "data": {
            "id": target_id,
            "name": "OpenAI: GPT-6.2 Sol",
            "architecture": {
                "input_modalities": ["text", "image"],
                "output_modalities": ["text"],
            },
            "endpoints": [
                {
                    "provider_name": "OpenAI",
                    "tag": "openai",
                    "pricing": {
                        "prompt": "0.000002",
                        "completion": "0.00001",
                        "input_cache_read": "0.0000002",
                        "discount": 0,
                    },
                    "quantization": "unknown",
                    "supported_parameters": ["tools"],
                    "context_length": 1050000,
                    "max_completion_tokens": 128000,
                    "uptime_last_5m": 100,
                    "uptime_last_30m": 100,
                    "uptime_last_1d": 100,
                    "status": 0,
                }
            ],
        }
    }
    with respx.mock(assert_all_called=False) as mock:
        _mock_frontend(mock, effective=None, stats=None, listed=None)
        mock.get(f"{API_BASE}/models").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "~openai/gpt-sol-latest",
                            "name": "OpenAI: GPT Sol Latest",
                            "alias_target": {
                                "slug": target_id,
                                "name": "OpenAI: GPT-6.2 Sol",
                            },
                        }
                    ]
                },
            )
        )
        alias_route = mock.get(
            f"{API_BASE}/models/~openai/gpt-sol-latest/endpoints"
        ).mock(return_value=httpx.Response(404))
        target_route = mock.get(f"{API_BASE}/models/{target_id}/endpoints").mock(
            return_value=httpx.Response(200, json=endpoints)
        )
        client = OpenRouterClient()
        catalog = CatalogService(client)
        result = await PricingService(client, catalog).analyze(
            "~openai/gpt-sol-latest"
        )
        await client.aclose()

    assert result["model"]["id"] == target_id
    assert result["model"]["name"] == "OpenAI: GPT-6.2 Sol"
    assert result["summary"]["endpoint_count"] == 1
    assert target_route.call_count == 1
    assert alias_route.call_count == 0
