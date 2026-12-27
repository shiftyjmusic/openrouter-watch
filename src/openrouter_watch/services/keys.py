from __future__ import annotations

from typing import Any

from ..errors import AppError, ValidationError
from ..openrouter.client import OpenRouterClient
from ..openrouter.keys import fetch_keys_payload, patch_key_payload
from .cache import TTLCache
from .utils import require_management_key, to_float

UNSET = object()

_KEY_FIELDS = (
    "hash",
    "name",
    "label",
    "limit",
    "limit_reset",
    "usage",
    "usage_daily",
    "limit_remaining",
    "include_byok_in_limit",
    "disabled",
    "workspace_id",
    "created_at",
    "last_used_at",
    "expires_at",
)

VALID_RESET_INTERVALS = ("daily", "weekly", "monthly")


class KeysService:
    def __init__(self, client: OpenRouterClient, *, workspace_ttl: float = 300.0) -> None:
        self._client = client
        self._workspace_ttl = workspace_ttl
        self._cache = TTLCache()

    async def list_keys(self) -> list[dict[str, Any]]:
        key = require_management_key()
        payload = await fetch_keys_payload(self._client, key)
        raw_keys = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(raw_keys, list):
            return []
        return [
            {field: item.get(field) for field in _KEY_FIELDS if field in item}
            for item in raw_keys
            if isinstance(item, dict)
        ]

    async def resolve_workspace_id(
        self, keys: list[dict[str, Any]] | None = None
    ) -> str | None:
        cached = self._cache.get("workspace_id", self._workspace_ttl)
        if cached is not None:
            return str(cached) or None
        if keys is None:
            try:
                keys = await self.list_keys()
            except AppError:
                keys = []
        counts: dict[str, int] = {}
        for item in keys:
            workspace_id = item.get("workspace_id")
            if workspace_id:
                counts[str(workspace_id)] = counts.get(str(workspace_id), 0) + 1
        workspace_id = max(counts.items(), key=lambda entry: entry[1])[0] if counts else None
        self._cache.set("workspace_id", workspace_id or "")
        return workspace_id

    async def update_key_limit(
        self,
        key_hash: str,
        *,
        limit: Any = UNSET,
        limit_reset: Any = UNSET,
        include_byok_in_limit: Any = UNSET,
    ) -> dict[str, Any]:
        key = require_management_key()
        hash_value = str(key_hash or "").strip()
        if not hash_value:
            raise ValidationError("key_hash_missing", "No API key hash was provided.")
        if limit is UNSET and limit_reset is UNSET and include_byok_in_limit is UNSET:
            raise ValidationError("key_update_empty", "No fields to update were provided.")

        body: dict[str, Any] = {}

        if limit is not UNSET:
            parsed_limit: float | None
            if limit is None or limit == "":
                parsed_limit = None
            else:
                parsed_limit = to_float(limit)
                if parsed_limit is None:
                    raise ValidationError("key_limit_invalid", "Limit is not a valid number.")
                if (
                    parsed_limit < 0
                    or parsed_limit >= 1_000_000
                    or (0 < parsed_limit < 0.000001)
                ):
                    raise ValidationError(
                        "key_limit_invalid",
                        "Limit must be 0 or between 0.000001 and 999999 USD (empty = unlimited).",
                    )
            body["limit"] = parsed_limit

        if limit_reset is not UNSET:
            if limit_reset is None or limit_reset == "":
                reset_value: str | None = None
            else:
                reset_value = str(limit_reset).strip().lower()
                if reset_value not in VALID_RESET_INTERVALS:
                    raise ValidationError(
                        "key_reset_invalid",
                        "Reset interval must be daily, weekly, monthly or empty.",
                    )
            body["limit_reset"] = reset_value

        if include_byok_in_limit is not UNSET:
            if not isinstance(include_byok_in_limit, bool):
                raise ValidationError(
                    "key_include_byok_invalid", "include_byok_in_limit must be a boolean."
                )
            body["include_byok_in_limit"] = include_byok_in_limit

        payload = await patch_key_payload(self._client, key, hash_value, body)
        data = payload.get("data") if isinstance(payload, dict) else None
        updated = data if isinstance(data, dict) else {}
        return {
            "key": {field: updated.get(field) for field in _KEY_FIELDS if field in updated}
        }
