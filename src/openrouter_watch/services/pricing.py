from __future__ import annotations

import asyncio
import math
from datetime import UTC, datetime
from typing import Any

from ..errors import ValidationError
from ..openrouter.client import OpenRouterClient
from ..openrouter.pricing import (
    fetch_effective_pricing,
    fetch_endpoint_stats,
    fetch_listed_pricing,
)
from .cache import TTLCache
from .catalog import (
    CatalogService,
    find_catalog_entry,
    split_model_variant,
)
from .utils import to_float

_PRICING_FIELDS = ("input", "output", "cache_read", "cache_write")

_WARNING_MESSAGES = {
    "no_providers": "No provider endpoints were found for this model.",
    "effective_unavailable": (
        "Effective pricing statistics could not be loaded - showing list prices."
    ),
    "effective_missing": (
        "No effective pricing data is available for this model yet - showing list prices."
    ),
    "stats_unavailable": "Performance statistics (throughput/latency) could not be loaded.",
}


def _warning(code: str) -> dict[str, str]:
    return {"code": code, "message": _WARNING_MESSAGES[code]}


_VALUE_WEIGHTS = {
    "effective_input": 0.20,
    "effective_output": 0.30,
    "throughput": 0.30,
    "cache_savings": 0.20,
}


def _best_ratio(best: float, value: float) -> float:
    if value <= 0:
        return 1.0 if best <= 0 else 1e-6
    if best <= 0:
        return 1e-6
    return min(best / value, 1.0)


def _cache_savings(row: dict[str, Any], cache_hit_rate: float) -> float:
    pricing = row.get("pricing") or {}
    list_input = to_float(pricing.get("input"))
    cache_read = to_float(pricing.get("cache_read"))
    if list_input is None or list_input <= 0 or cache_read is None:
        return 0.0
    rate = max(0.0, min(1.0, cache_hit_rate))
    return max(0.0, min(1.0, rate * (1.0 - cache_read / list_input)))


def _value_leaders(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    eligible: list[tuple[dict[str, Any], float, float, float, float]] = []
    for row in rows:
        effective = row.get("effective") or {}
        performance = row.get("performance") or {}
        eff_in = to_float(effective.get("input"))
        eff_out = to_float(effective.get("output"))
        throughput = to_float(performance.get("throughput"))
        cache_hit = to_float(effective.get("cache_hit_rate"))
        if (
            eff_in is None
            or eff_out is None
            or throughput is None
            or cache_hit is None
            or eff_in < 0
            or eff_out < 0
            or throughput <= 0
        ):
            continue
        eligible.append(
            (row, eff_in, eff_out, throughput, _cache_savings(row, cache_hit))
        )

    if not eligible:
        return []

    best_in = min(item[1] for item in eligible)
    best_out = min(item[2] for item in eligible)
    best_throughput = max(item[3] for item in eligible)
    best_cache_savings = max(item[4] for item in eligible)

    scored: list[tuple[dict[str, Any], float, float]] = []
    for row, eff_in, eff_out, throughput, cache_savings in eligible:
        raw = math.prod(
            (
                _best_ratio(best_in, eff_in) ** _VALUE_WEIGHTS["effective_input"],
                _best_ratio(best_out, eff_out) ** _VALUE_WEIGHTS["effective_output"],
                min(throughput / best_throughput, 1.0) ** _VALUE_WEIGHTS["throughput"],
                _best_ratio(best_cache_savings, cache_savings)
                ** _VALUE_WEIGHTS["cache_savings"],
            )
        )
        scored.append((row, raw, cache_savings))

    scored.sort(
        key=lambda item: (
            -item[1],
            str(item[0].get("provider_name") or "").lower(),
            str(item[0].get("endpoint_tag") or ""),
        )
    )
    top: list[tuple[dict[str, Any], float, float]] = []
    seen_providers: set[str] = set()
    for row, raw, cache_savings in scored:
        provider_key = str(row.get("provider_slug") or row.get("provider_name") or "")
        if provider_key in seen_providers:
            continue
        seen_providers.add(provider_key)
        top.append((row, raw, cache_savings))
        if len(top) == 3:
            break
    best_raw = top[0][1]
    leaders: list[dict[str, Any]] = []
    for rank, (row, raw, cache_savings) in enumerate(top, start=1):
        effective = row.get("effective") or {}
        performance = row.get("performance") or {}
        pricing = row.get("pricing") or {}
        leaders.append(
            {
                "rank": rank,
                "endpoint_id": row.get("endpoint_id"),
                "endpoint_tag": row.get("endpoint_tag"),
                "provider_name": row.get("provider_name"),
                "provider_slug": row.get("provider_slug"),
                "score": round(100 * raw / best_raw, 1) if best_raw > 0 else 0.0,
                "effective_input": effective.get("input"),
                "effective_output": effective.get("output"),
                "throughput": performance.get("throughput"),
                "cache_hit_rate": effective.get("cache_hit_rate"),
                "cache_read_price": pricing.get("cache_read"),
                "list_input_price": pricing.get("input"),
                "cache_savings": round(cache_savings, 4),
            }
        )
    return leaders


def _last_price_change(series: dict[str, Any]) -> dict[str, Any] | None:
    changes: list[dict[str, Any]] = []
    field_map = (("input", "input"), ("output", "output"), ("cacheRead", "cache_read"))
    for source_field, target_field in field_map:
        points = series.get(source_field)
        if not isinstance(points, list):
            continue
        cleaned: list[tuple[str, float | None]] = []
        for point in points:
            if not isinstance(point, dict):
                continue
            cleaned.append((str(point.get("at") or ""), to_float(point.get("value"))))
        cleaned.sort(key=lambda item: item[0])
        previous: tuple[str, float | None] | None = None
        for at, value in cleaned:
            if previous is not None and value is not None and previous[1] is not None:
                if abs(value - previous[1]) > 1e-12:
                    changes.append(
                        {
                            "field": target_field,
                            "at": at,
                            "from": previous[1],
                            "to": value,
                        }
                    )
            previous = (at, value)
    if not changes:
        return None
    changes.sort(key=lambda change: str(change.get("at") or ""))
    return changes[-1]


def _pricing_from_display(
    display_pricing: Any, fallback_raw: dict[str, Any]
) -> dict[str, Any]:
    input_value: float | None = None
    output_value: float | None = None
    cache_value: float | None = None
    unit_label: str | None = None
    generic_value: float | None = None
    generic_unit: str | None = None
    generic_label: str | None = None

    if isinstance(display_pricing, list):
        for item in display_pricing:
            if not isinstance(item, dict):
                continue
            label = str(item.get("sku_label") or "").lower()
            price = to_float(item.get("price"))
            if price is None:
                continue
            multiplier = to_float(item.get("displayMultiplier"))
            value = price * (multiplier if multiplier and multiplier > 0 else 1)
            unit = str(item.get("unitLabel") or "")
            if label.startswith("input"):
                input_value = value
                unit_label = unit or unit_label
            elif label.startswith("output"):
                output_value = value
            elif "cache read" in label:
                cache_value = value
            elif generic_value is None:
                generic_value = value
                generic_unit = unit or None
                generic_label = str(item.get("sku_label") or "") or None

    if input_value is None and output_value is None and generic_value is not None:
        return {
            "input": generic_value,
            "output": None,
            "cache_read": None,
            "cache_write": None,
            "discount": to_float(fallback_raw.get("discount")),
            "unit": generic_unit,
            "label": generic_label,
        }
    if input_value is not None or output_value is not None:
        return {
            "input": input_value,
            "output": output_value,
            "cache_read": cache_value,
            "cache_write": None,
            "discount": to_float(fallback_raw.get("discount")),
            "unit": unit_label,
            "label": None,
        }

    def per_million(field: str) -> float | None:
        value = to_float(fallback_raw.get(field))
        return None if value is None else value * 1_000_000

    return {
        "input": per_million("prompt"),
        "output": per_million("completion"),
        "cache_read": per_million("input_cache_read"),
        "cache_write": per_million("input_cache_write"),
        "discount": to_float(fallback_raw.get("discount")),
        "unit": "/M tokens",
        "label": None,
    }


def _build_row(
    official: dict[str, Any] | None,
    stats: dict[str, Any] | None,
    effective: dict[str, Any] | None,
    history: dict[str, Any] | None,
) -> dict[str, Any]:
    official = official or {}
    stats = stats or {}
    effective = effective or {}
    history = history or {}

    raw_provider_info = stats.get("provider_info")
    provider_info: dict[str, Any] = (
        raw_provider_info if isinstance(raw_provider_info, dict) else {}
    )
    provider_slug = (
        stats.get("provider_permaslug")
        or provider_info.get("slug")
        or effective.get("providerSlug")
        or str(stats.get("provider_slug") or "").split("/")[0]
        or str(official.get("provider_name") or "").strip().lower().replace(" ", "-")
    )
    provider_slug = str(provider_slug).split("/")[0]

    provider_name = (
        official.get("provider_name")
        or stats.get("provider_display_name")
        or stats.get("provider_name")
        or effective.get("providerName")
        or provider_slug
    )
    endpoint_tag = stats.get("provider_slug") or official.get("tag") or ""

    raw_pricing = official.get("pricing") or stats.get("pricing") or {}
    pricing_raw: dict[str, Any] = raw_pricing if isinstance(raw_pricing, dict) else {}
    pricing = _pricing_from_display(stats.get("display_pricing"), pricing_raw)

    eff_input = to_float(effective.get("effectiveInputPrice"))
    eff_output = to_float(effective.get("effectiveOutputPrice"))
    effective_block: dict[str, Any] | None = None
    if eff_input is not None or eff_output is not None:
        effective_block = {
            "input": eff_input,
            "output": eff_output,
            "cache_hit_rate": to_float(effective.get("cacheHitRate")),
            "total_tokens": to_float(effective.get("totalTokens")),
        }

    raw_perf = stats.get("stats")
    perf_raw: dict[str, Any] = raw_perf if isinstance(raw_perf, dict) else {}
    throughput = to_float(perf_raw.get("p50_throughput"))
    latency = to_float(perf_raw.get("p50_latency"))
    if throughput is None:
        throughput = to_float(official.get("throughput_last_30m"))
    if latency is None:
        latency = to_float(official.get("latency_last_30m"))

    supported_params = official.get("supported_parameters") or stats.get(
        "supported_parameters"
    )
    supports_tools = bool(
        official.get("supports_tool_choice")
        or (isinstance(supported_params, list) and "tools" in supported_params)
    )

    status = official.get("status")
    if status is None:
        status = stats.get("status")

    return {
        "endpoint_id": stats.get("id") or effective.get("endpointId") or None,
        "provider_name": str(provider_name),
        "provider_slug": provider_slug,
        "endpoint_tag": str(endpoint_tag),
        "quantization": official.get("quantization") or stats.get("quantization"),
        "service_tier": stats.get("service_tier") or official.get("service_tier"),
        "zdr": bool(stats.get("is_zdr")),
        "context_length": official.get("context_length") or stats.get("context_length"),
        "max_completion_tokens": official.get("max_completion_tokens")
        or stats.get("max_completion_tokens"),
        "pricing": pricing,
        "effective": effective_block,
        "performance": {
            "throughput": throughput,
            "latency": latency,
            "mean_latency": to_float(perf_raw.get("mean_latency")),
            "request_count": to_float(perf_raw.get("request_count")),
            "window_minutes": perf_raw.get("window_minutes"),
        },
        "uptime": {
            "last_5m": to_float(official.get("uptime_last_5m")),
            "last_30m": to_float(official.get("uptime_last_30m")),
            "last_1d": to_float(official.get("uptime_last_1d")),
        },
        "status": status,
        "supports_tools": supports_tools,
        "last_price_change": _last_price_change(history) if history else None,
    }


def _build_stats_overlay(
    official_row: dict[str, Any],
    stats: dict[str, Any],
    effective: dict[str, Any] | None,
    history: dict[str, Any] | None,
) -> dict[str, Any]:
    merged = _build_row(official=None, stats=stats, effective=effective, history=history)
    for field in (
        "provider_name",
        "quantization",
        "service_tier",
        "context_length",
        "max_completion_tokens",
        "uptime",
        "status",
        "supports_tools",
    ):
        value = official_row.get(field)
        if field == "provider_name":
            if value:
                merged[field] = value
        elif field == "uptime":
            if isinstance(value, dict) and any(v is not None for v in value.values()):
                merged[field] = value
        elif field in ("context_length", "max_completion_tokens"):
            if value:
                merged[field] = value
        elif field == "status":
            if value is not None:
                merged[field] = value
        elif field == "supports_tools":
            merged[field] = bool(value) or bool(merged.get(field))
        elif value and value != "unknown":
            merged[field] = value

    official_perf = official_row.get("performance") or {}
    merged_perf = merged.get("performance") or {}
    for field in ("throughput", "latency"):
        if merged_perf.get(field) is None and official_perf.get(field) is not None:
            merged_perf[field] = official_perf[field]
    merged["performance"] = merged_perf

    official_pricing = official_row.get("pricing") or {}
    merged_pricing = merged.get("pricing") or {}
    if all(merged_pricing.get(field) is None for field in _PRICING_FIELDS):
        if any(official_pricing.get(field) is not None for field in _PRICING_FIELDS):
            merged["pricing"] = official_pricing
    if official_row.get("endpoint_tag") and not merged.get("endpoint_tag"):
        merged["endpoint_tag"] = official_row["endpoint_tag"]
    return merged


def _row_sort_key(row: dict[str, Any]) -> tuple[Any, ...]:
    effective = row.get("effective") or {}
    pricing = row.get("pricing") or {}
    eff_in = effective.get("input")
    eff_out = effective.get("output")
    listed_in = pricing.get("input")
    infinity = float("inf")
    return (
        eff_in is None,
        eff_in if eff_in is not None else infinity,
        eff_out is None,
        eff_out if eff_out is not None else infinity,
        listed_in is None,
        listed_in if listed_in is not None else infinity,
        str(row.get("provider_name") or "").lower(),
    )


class PricingService:
    def __init__(
        self,
        client: OpenRouterClient,
        catalog: CatalogService,
        *,
        analysis_ttl: float = 60.0,
    ) -> None:
        self._client = client
        self._catalog = catalog
        self._analysis_ttl = analysis_ttl
        self._cache = TTLCache()

    async def analyze(self, model_id: str, force: bool = False) -> dict[str, Any]:
        requested_model_id = (model_id or "").strip()
        if not requested_model_id:
            raise ValidationError("model_id_missing", "No model id was provided.")
        model_id = await self._catalog.resolve_model_id(requested_model_id)

        cache_key = ("analysis", model_id)
        cached = self._cache.get(cache_key, self._analysis_ttl, force)
        if cached is not None:
            return dict(cached)

        base_id, variant_suffix = split_model_variant(model_id)
        catalog = await self._catalog.get_catalog()
        entry = find_catalog_entry(catalog, base_id, variant_suffix or "standard")
        variant = (
            "free"
            if variant_suffix == "free" or (entry or {}).get("variant") == "free"
            else "standard"
        )

        official_data = await self._catalog.fetch_endpoints(model_id)
        endpoints_official = official_data.get("endpoints")
        if not isinstance(endpoints_official, list):
            endpoints_official = []

        canonical = str((entry or {}).get("permaslug") or "")
        if not canonical:
            canonical = base_id
        if canonical.startswith("~"):
            canonical = canonical[1:]
        if canonical.endswith(":free"):
            canonical = canonical[: -len(":free")]
        if canonical.endswith(":batch"):
            canonical = canonical[: -len(":batch")]
        if not canonical and endpoints_official:
            canonical = str(endpoints_official[0].get("model_id") or base_id)

        eff_data, stats_data, listed_data = await asyncio.gather(
            fetch_effective_pricing(self._client, canonical, variant),
            fetch_endpoint_stats(self._client, canonical, variant),
            fetch_listed_pricing(self._client, canonical, variant),
        )

        summaries = (
            eff_data.get("providerSummaries") if isinstance(eff_data, dict) else None
        )
        if not isinstance(summaries, list):
            summaries = []
        eff_by_id: dict[str, dict[str, Any]] = {}
        for item in summaries:
            if isinstance(item, dict) and item.get("endpointId"):
                eff_by_id[str(item["endpointId"])] = item

        history_series = (
            listed_data.get("series") if isinstance(listed_data, dict) else None
        )
        hist_by_id: dict[str, dict[str, Any]] = {}
        if isinstance(history_series, list):
            for item in history_series:
                if isinstance(item, dict) and item.get("endpointId"):
                    hist_by_id[str(item["endpointId"])] = item

        stats_list = stats_data if isinstance(stats_data, list) else []

        rows: list[dict[str, Any]] = []
        seen_keys: set[str] = set()

        for endpoint in endpoints_official:
            if not isinstance(endpoint, dict):
                continue
            key = str(endpoint.get("tag") or f"official:{endpoint.get('provider_name')}")
            if key in seen_keys:
                continue
            seen_keys.add(key)
            rows.append(
                _build_row(official=endpoint, stats=None, effective=None, history=None)
            )

        row_by_key: dict[str, dict[str, Any]] = {}
        for row in rows:
            tag = str(row["endpoint_tag"] or f"official:{row['provider_name']}")
            row_by_key[tag] = row

        for endpoint in stats_list:
            if not isinstance(endpoint, dict):
                continue
            tag = str(endpoint.get("provider_slug") or "")
            endpoint_id = str(endpoint.get("id") or "")
            effective = eff_by_id.get(endpoint_id)
            history = hist_by_id.get(endpoint_id)
            if tag and tag in row_by_key:
                row_by_key[tag].update(
                    _build_stats_overlay(row_by_key[tag], endpoint, effective, history)
                )
            else:
                key = tag or f"stats:{endpoint_id or endpoint.get('provider_name')}"
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                rows.append(
                    _build_row(
                        official=None, stats=endpoint, effective=effective, history=history
                    )
                )

        rows.sort(key=_row_sort_key)

        eff_rows = [
            row for row in rows if (row.get("effective") or {}).get("input") is not None
        ]
        out_rows = [
            row for row in rows if (row.get("effective") or {}).get("output") is not None
        ]

        def provider_ref(row: dict[str, Any], value: float) -> dict[str, Any]:
            return {
                "endpoint_id": row.get("endpoint_id"),
                "endpoint_tag": row.get("endpoint_tag"),
                "provider_name": row.get("provider_name"),
                "provider_slug": row.get("provider_slug"),
                "value": value,
            }

        cheapest_input: dict[str, Any] | None = None
        if eff_rows:
            best = min(
                eff_rows,
                key=lambda r: (
                    float((r["effective"] or {}).get("input", float("inf"))),
                    float((r["effective"] or {}).get("output") or float("inf")),
                    str(r.get("provider_name") or ""),
                ),
            )
            cheapest_input = provider_ref(
                best, float((best["effective"] or {})["input"])
            )

        cheapest_output: dict[str, Any] | None = None
        if out_rows:
            best = min(
                out_rows,
                key=lambda r: (
                    float((r["effective"] or {}).get("output", float("inf"))),
                    float((r["effective"] or {}).get("input") or float("inf")),
                    str(r.get("provider_name") or ""),
                ),
            )
            cheapest_output = provider_ref(
                best, float((best["effective"] or {})["output"])
            )

        warnings: list[dict[str, str]] = []
        if not rows:
            warnings.append(_warning("no_providers"))
        else:
            if eff_data is None:
                warnings.append(_warning("effective_unavailable"))
            elif not eff_rows:
                warnings.append(_warning("effective_missing"))
            if stats_data is None:
                warnings.append(_warning("stats_unavailable"))
        warnings = list({item["code"]: item for item in warnings}.values())

        total_tokens = 0.0
        for item in summaries:
            if isinstance(item, dict):
                value = to_float(item.get("totalTokens"))
                if value:
                    total_tokens += value

        weighted_input = (
            to_float(eff_data.get("weightedInputPrice"))
            if isinstance(eff_data, dict)
            else None
        )
        weighted_output = (
            to_float(eff_data.get("weightedOutputPrice"))
            if isinstance(eff_data, dict)
            else None
        )
        weighted_cache = (
            to_float(eff_data.get("weightedCacheHitRate"))
            if isinstance(eff_data, dict)
            else None
        )

        context_length = (
            (entry or {}).get("context_length")
            or max(
                (int(r.get("context_length") or 0) for r in rows if r.get("context_length")),
                default=0,
            )
            or official_data.get("context_length")
        )
        input_modalities = list((entry or {}).get("input_modalities") or [])
        output_modalities = list((entry or {}).get("output_modalities") or [])
        if not input_modalities and not output_modalities:
            raw_architecture = official_data.get("architecture")
            architecture: dict[str, Any] = (
                raw_architecture if isinstance(raw_architecture, dict) else {}
            )
            input_modalities = [str(x) for x in (architecture.get("input_modalities") or [])]
            output_modalities = [
                str(x) for x in (architecture.get("output_modalities") or [])
            ]

        model_info = {
            "id": model_id,
            "name": (entry or {}).get("name")
            or official_data.get("name")
            or model_id,
            "canonical_slug": canonical,
            "context_length": context_length or None,
            "is_free": bool((entry or {}).get("is_free")) or variant == "free",
            "pricing": (entry or {}).get("pricing") or {},
            "input_modalities": input_modalities,
            "output_modalities": output_modalities,
            "url": f"https://openrouter.ai/{base_id}#pricing",
        }

        result = {
            "model": model_info,
            "variant": variant,
            "permaslug": canonical,
            "fetched_at": datetime.now(UTC).isoformat(),
            "summary": {
                "weighted_input_price": weighted_input,
                "weighted_output_price": weighted_output,
                "weighted_cache_hit_rate": weighted_cache,
                "endpoint_count": len(rows),
                "effective_count": len(eff_rows),
                "provider_count": len(
                    {r["provider_slug"] for r in rows if r.get("provider_slug")}
                ),
                "total_tokens": total_tokens or None,
                "cheapest_input": cheapest_input,
                "cheapest_output": cheapest_output,
                "value_leaders": _value_leaders(rows),
            },
            "providers": rows,
            "warnings": warnings,
        }
        self._cache.set(cache_key, result)
        return result
