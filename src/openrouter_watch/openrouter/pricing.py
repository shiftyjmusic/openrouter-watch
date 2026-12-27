from __future__ import annotations

from typing import Any

from .client import FRONTEND_BASE, OpenRouterClient


async def fetch_effective_pricing(
    client: OpenRouterClient, permaslug: str, variant: str
) -> Any | None:
    return await client.get_optional_data(
        f"{FRONTEND_BASE}/stats/effective-pricing",
        params={"permaslug": permaslug, "variant": variant},
    )


async def fetch_endpoint_stats(
    client: OpenRouterClient, permaslug: str, variant: str
) -> Any | None:
    return await client.get_optional_data(
        f"{FRONTEND_BASE}/stats/endpoint",
        params={"permaslug": permaslug, "variant": variant},
    )


async def fetch_listed_pricing(
    client: OpenRouterClient, permaslug: str, variant: str, range_: str = "3m"
) -> Any | None:
    return await client.get_optional_data(
        f"{FRONTEND_BASE}/stats/listed-pricing",
        params={"permaslug": permaslug, "variant": variant, "range": range_},
    )
