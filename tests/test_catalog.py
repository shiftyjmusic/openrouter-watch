from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from openrouter_watch.openrouter.client import API_BASE, FRONTEND_BASE, OpenRouterClient
from openrouter_watch.services.catalog import CatalogService

FIXTURES = Path(__file__).parent / "fixtures"


def _catalog_payload() -> dict[str, Any]:
    return json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))


async def test_search_catalog_prefers_standard_variant() -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{FRONTEND_BASE}/catalog/catalog/models").mock(
            return_value=httpx.Response(200, json=_catalog_payload())
        )
        client = OpenRouterClient()
        service = CatalogService(client)
        result = await service.search_models("claude", limit=10)
        await client.aclose()

    assert result["total"] == 1
    item = result["items"][0]
    assert item["id"] == "anthropic/claude-fable-5.2"
    assert item["name"] == "Anthropic: Claude Fable 5.2"
    assert item["variant"] == "standard"
    assert item["display_price"] == 8.0
    assert item["display_unit"] == "/M tokens"


async def test_search_finds_non_text_models_with_their_units() -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{FRONTEND_BASE}/catalog/catalog/models").mock(
            return_value=httpx.Response(200, json=_catalog_payload())
        )
        client = OpenRouterClient()
        service = CatalogService(client)
        eleven = await service.search_models("eleven")
        banana = await service.search_models("nano banana")
        await client.aclose()

    assert eleven["total"] == 1
    eleven_item = eleven["items"][0]
    assert eleven_item["id"] == "elevenlabs/eleven-v4"
    assert eleven_item["output_modalities"] == ["speech"]
    assert eleven_item["display_price"] == 80.0
    assert eleven_item["display_unit"] == "/M characters"

    assert banana["total"] == 1
    banana_item = banana["items"][0]
    assert banana_item["id"] == "google/gemini-nano-banana-3"
    assert "image" in banana_item["output_modalities"]


async def test_resolve_alias_model_id_via_official_models() -> None:
    with respx.mock(assert_all_called=False) as mock:
        route = mock.get(f"{API_BASE}/models").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "~openai/gpt-sol-latest",
                            "name": "OpenAI: GPT Sol Latest",
                            "canonical_slug": "~openai/gpt-sol-latest",
                            "alias_target": {
                                "slug": "openai/gpt-6.2-sol",
                                "name": "OpenAI: GPT-6.2 Sol",
                            },
                        },
                        {
                            "id": "openai/gpt-6.2-sol",
                            "name": "OpenAI: GPT-6.2 Sol",
                        },
                    ]
                },
            )
        )
        client = OpenRouterClient()
        service = CatalogService(client)
        resolved = await service.resolve_model_id("~openai/gpt-sol-latest")
        direct = await service.resolve_model_id("openai/gpt-6.2-sol")
        await client.aclose()

    assert resolved == "openai/gpt-6.2-sol"
    assert direct == "openai/gpt-6.2-sol"
    assert route.call_count == 1


async def test_search_falls_back_to_official_models() -> None:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{FRONTEND_BASE}/catalog/catalog/models").mock(
            return_value=httpx.Response(503)
        )
        mock.get(f"{API_BASE}/models").mock(
            return_value=httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "deepseek/deepseek-v4.1-flash-1214",
                            "name": "DeepSeek: DeepSeek V4.1 Flash 1214",
                            "canonical_slug": "deepseek/deepseek-v4.1-flash-20261214",
                            "context_length": 1048576,
                            "created": 1797250980,
                            "architecture": {
                                "input_modalities": ["text", "image"],
                                "output_modalities": ["text"],
                            },
                            "pricing": {
                                "prompt": "0.000000035",
                                "completion": "0.00000022",
                            },
                        }
                    ]
                },
            )
        )
        client = OpenRouterClient()
        service = CatalogService(client)
        result = await service.search_models("deepseek")
        await client.aclose()

    assert result["total"] == 1
    item = result["items"][0]
    assert item["id"] == "deepseek/deepseek-v4.1-flash-1214"
    assert item["output_modalities"] == ["text"]
    assert item["display_price"] == pytest.approx(0.035)
    assert item["display_unit"] == "/M tokens"
