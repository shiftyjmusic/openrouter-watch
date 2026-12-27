from __future__ import annotations

from datetime import datetime
from typing import Any

from ..errors import UpstreamError
from ..openrouter.catalog import (
    fetch_catalog,
    fetch_official_endpoints,
    fetch_official_models,
)
from ..openrouter.client import OpenRouterClient
from .cache import TTLCache
from .utils import to_float

_CATALOG_VARIANT_PRIORITY = {"standard": 0, "free": 1, "batch": 2, "tee": 3}


def iso_to_epoch(value: Any) -> int:
    if not value:
        return 0
    try:
        return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp())
    except ValueError:
        return 0


def _display_price_from_pricing(
    display_pricing: Any,
) -> tuple[float | None, str, str | None]:
    display_price: float | None = None
    display_unit = ""
    first_display: dict[str, Any] | None = None
    if isinstance(display_pricing, list):
        for item in display_pricing:
            if not isinstance(item, dict):
                continue
            price = to_float(item.get("price"))
            if price is None:
                continue
            if first_display is None:
                first_display = item
            sku_label = str(item.get("sku_label") or "").lower()
            if not sku_label.startswith("input"):
                continue
            multiplier = to_float(item.get("displayMultiplier"))
            display_price = price * (multiplier if multiplier and multiplier > 0 else 1)
            display_unit = str(item.get("unitLabel") or "")
            break
    if display_price is None and first_display is not None:
        price = to_float(first_display.get("price"))
        multiplier = to_float(first_display.get("displayMultiplier"))
        if price is not None:
            display_price = price * (multiplier if multiplier and multiplier > 0 else 1)
        display_unit = str(first_display.get("unitLabel") or "")
    display_label: str | None = None
    if display_price is None:
        return None, "", None
    if first_display is not None and not display_unit.lower().endswith("tokens"):
        display_label = str(first_display.get("sku_label") or "") or None
    return display_price, display_unit, display_label


def normalize_catalog_entries(raw_entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for entry in raw_entries:
        if not isinstance(entry, dict):
            continue
        slug = str(entry.get("slug") or "").strip()
        if not slug or slug.startswith("~"):
            continue
        raw_endpoint = entry.get("endpoint")
        endpoint: dict[str, Any] = raw_endpoint if isinstance(raw_endpoint, dict) else {}
        variant = str(endpoint.get("variant") or "standard")
        raw_pricing = endpoint.get("pricing")
        pricing_raw: dict[str, Any] = raw_pricing if isinstance(raw_pricing, dict) else {}
        prompt = to_float(pricing_raw.get("prompt"))
        completion = to_float(pricing_raw.get("completion"))
        display_price, display_unit, display_label = _display_price_from_pricing(
            endpoint.get("display_pricing")
        )
        if display_price is None and prompt is not None:
            display_price = prompt * 1_000_000
            display_unit = "/M tokens"
        items.append(
            {
                "slug": slug,
                "variant": variant,
                "id": slug if variant == "standard" else f"{slug}:{variant}",
                "name": str(entry.get("name") or slug),
                "author": str(entry.get("author") or ""),
                "permaslug": str(entry.get("permaslug") or slug),
                "context_length": entry.get("context_length") or endpoint.get("context_length"),
                "input_modalities": [
                    str(x) for x in (entry.get("input_modalities") or []) if x
                ],
                "output_modalities": [
                    str(x) for x in (entry.get("output_modalities") or []) if x
                ],
                "pricing": {
                    "prompt": prompt,
                    "completion": completion,
                    "input_cache_read": to_float(pricing_raw.get("input_cache_read")),
                },
                "display_price": display_price,
                "display_unit": display_unit,
                "display_label": display_label,
                "created": iso_to_epoch(entry.get("created_at")),
                "is_free": bool(endpoint.get("is_free"))
                or (prompt == 0 and completion == 0),
            }
        )
    return items


def normalize_official_models(raw_models: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for raw in raw_models:
        if not isinstance(raw, dict):
            continue
        model_id = str(raw.get("id") or "").strip()
        if not model_id or model_id.startswith("~"):
            continue
        base_slug = model_id
        variant = "standard"
        tail = model_id.rsplit("/", 1)[-1]
        if ":" in tail:
            base_slug, suffix = model_id.rsplit(":", 1)
            variant = suffix or "standard"
        raw_pricing = raw.get("pricing")
        pricing_raw: dict[str, Any] = raw_pricing if isinstance(raw_pricing, dict) else {}
        prompt = to_float(pricing_raw.get("prompt"))
        completion = to_float(pricing_raw.get("completion"))
        raw_architecture = raw.get("architecture")
        architecture: dict[str, Any] = (
            raw_architecture if isinstance(raw_architecture, dict) else {}
        )
        items.append(
            {
                "slug": base_slug,
                "variant": variant,
                "id": model_id,
                "name": str(raw.get("name") or model_id),
                "author": base_slug.split("/", 1)[0],
                "permaslug": str(raw.get("canonical_slug") or base_slug),
                "context_length": raw.get("context_length"),
                "input_modalities": [
                    str(x) for x in (architecture.get("input_modalities") or []) if x
                ],
                "output_modalities": [
                    str(x) for x in (architecture.get("output_modalities") or []) if x
                ],
                "pricing": {
                    "prompt": prompt,
                    "completion": completion,
                    "input_cache_read": to_float(pricing_raw.get("input_cache_read")),
                },
                "display_price": prompt * 1_000_000 if prompt is not None else None,
                "display_unit": "/M tokens" if prompt is not None else "",
                "display_label": None,
                "created": int(raw.get("created") or 0),
                "is_free": prompt == 0 and completion == 0,
            }
        )
    return items


def pick_catalog_variants(catalog: list[dict[str, Any]]) -> list[dict[str, Any]]:
    best: dict[str, dict[str, Any]] = {}
    for item in catalog:
        slug = str(item["slug"])
        current = best.get(slug)
        if current is None or _CATALOG_VARIANT_PRIORITY.get(
            str(item["variant"]), 9
        ) < _CATALOG_VARIANT_PRIORITY.get(str(current["variant"]), 9):
            best[slug] = item
    return list(best.values())


def find_catalog_entry(
    catalog: list[dict[str, Any]], base_slug: str, variant: str
) -> dict[str, Any] | None:
    exact: dict[str, Any] | None = None
    standard: dict[str, Any] | None = None
    fallback: dict[str, Any] | None = None
    for item in catalog:
        if item["slug"] != base_slug:
            continue
        if fallback is None:
            fallback = item
        if item["variant"] == variant:
            exact = item
        if item["variant"] == "standard":
            standard = item
    return exact or standard or fallback


def split_model_variant(model_id: str) -> tuple[str, str | None]:
    tail = model_id.rsplit("/", 1)[-1]
    if ":" in tail:
        base, variant = model_id.rsplit(":", 1)
        return base, variant or None
    return model_id, None


def _search_score(item: dict[str, Any], query: str) -> int:
    model_id = str(item["id"]).lower()
    name = str(item["name"]).lower()
    if model_id == query or model_id.split("/")[-1] == query:
        return 0
    if model_id.startswith(query) or name.startswith(query):
        return 1
    if query in model_id or query in name:
        return 2
    return 3


def _search_haystack(item: dict[str, Any]) -> str:
    modalities = " ".join(
        [str(x) for x in (item.get("input_modalities") or [])]
        + [str(x) for x in (item.get("output_modalities") or [])]
    )
    return f"{item['id']} {item['name']} {item.get('author') or ''} {modalities}".lower()


class CatalogService:
    def __init__(self, client: OpenRouterClient, *, catalog_ttl: float = 900.0) -> None:
        self._client = client
        self._catalog_ttl = catalog_ttl
        self._cache = TTLCache()

    async def get_catalog(self, force: bool = False) -> list[dict[str, Any]]:
        cached = self._cache.get("catalog", self._catalog_ttl, force)
        if cached is not None:
            return list(cached)
        raw = await fetch_catalog(self._client)
        items = normalize_catalog_entries(raw)
        if not items:
            raw_models = await fetch_official_models(self._client)
            items = normalize_official_models(raw_models)
        self._cache.set("catalog", items)
        return items

    async def search_models(
        self, query: str = "", limit: int = 40, force: bool = False
    ) -> dict[str, Any]:
        catalog = await self.get_catalog(force=force)
        candidates = pick_catalog_variants(catalog)
        q = (query or "").strip().lower()
        capped_limit = max(1, min(int(limit or 40), 100))

        if not q:
            ordered = sorted(candidates, key=lambda m: -(m.get("created") or 0))
            return {"items": ordered[:capped_limit], "total": len(ordered), "query": q}

        tokens = q.split()
        matched = [
            item for item in candidates if all(token in _search_haystack(item) for token in tokens)
        ]
        matched.sort(
            key=lambda item: (_search_score(item, q), -(item.get("created") or 0), item["id"])
        )
        return {"items": matched[:capped_limit], "total": len(matched), "query": q}

    async def fetch_endpoints(self, model_id: str) -> dict[str, Any]:
        data = await fetch_official_endpoints(self._client, model_id)
        if not data:
            raise UpstreamError("invalid_response", "OpenRouter returned no endpoint data.")
        return data

    async def resolve_model_id(self, model_id: str) -> str:
        requested = (model_id or "").strip()
        if not requested.startswith("~"):
            return requested
        cached_aliases = self._cache.get("aliases", self._catalog_ttl)
        if isinstance(cached_aliases, dict):
            aliases = cached_aliases
        else:
            aliases = {}
            for raw in await fetch_official_models(self._client):
                if not isinstance(raw, dict):
                    continue
                alias_id = str(raw.get("id") or "").strip()
                target = raw.get("alias_target")
                if not alias_id.startswith("~") or not isinstance(target, dict):
                    continue
                slug = str(target.get("slug") or "").strip()
                if slug and not slug.startswith("~"):
                    aliases[alias_id] = slug
            self._cache.set("aliases", aliases)
        target = aliases.get(requested)
        return target if isinstance(target, str) and target else requested
