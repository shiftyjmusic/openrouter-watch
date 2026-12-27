from __future__ import annotations

import asyncio
from typing import Any

from ..errors import (
    AppError,
    AuthError,
    ConflictError,
    ForbiddenError,
    MissingManagementKeyError,
    NotFoundError,
    ValidationError,
)
from ..openrouter import policies as policies_api
from ..openrouter.client import OpenRouterClient
from .keys import KeysService
from .utils import dedupe, require_management_key

DEFAULT_POLICY_NAME = "OpenRouter Watch - Provider Lock"


def _clean_legacy_name(name: str) -> str:
    suffix = " model & provider access"
    if name.lower().endswith(suffix):
        return name[: -len(suffix)].strip() or name
    return name


def _extract_policy_id(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    target = data if isinstance(data, dict) else payload
    policy_id = target.get("id")
    return str(policy_id) if policy_id else None


def _normalize_policy(item: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
    config = (
        detail.get("config")
        if isinstance(detail.get("config"), dict)
        else (item.get("config") or {})
    )
    providers = config.get("allowed_providers") if isinstance(config, dict) else None
    models = config.get("allowed_models") if isinstance(config, dict) else None
    key_hashes = detail.get("api_key_hashes")
    member_ids = detail.get("member_ids")
    legacy_ids = item.get("legacy_guardrail_ids")
    legacy_mapped = bool(
        item.get("is_legacy_mapped")
        or detail.get("reference") == "legacy_mapping"
        or (isinstance(legacy_ids, list) and legacy_ids)
    )
    return {
        "id": item.get("id") or detail.get("id"),
        "name": detail.get("name") or item.get("name") or "",
        "policy_type": "model_availability",
        "allowed_providers": dedupe([str(p) for p in providers])
        if isinstance(providers, list)
        else [],
        "allowed_models": dedupe([str(m) for m in models]) if isinstance(models, list) else [],
        "api_key_hashes": dedupe([str(h) for h in key_hashes if h])
        if isinstance(key_hashes, list)
        else [],
        "member_ids": [str(m) for m in member_ids if m]
        if isinstance(member_ids, list)
        else [],
        "api_key_count": item.get("api_key_count"),
        "is_workspace_default": bool(
            item.get("is_workspace_default") or detail.get("is_workspace_default")
        ),
        "is_legacy_mapped": legacy_mapped,
        "legacy_guardrail_ids": [str(g) for g in legacy_ids if g]
        if isinstance(legacy_ids, list)
        else [],
        "updated_at": detail.get("updated_at") or item.get("updated_at"),
    }


def _is_fatal_management_error(exc: AppError) -> bool:
    return isinstance(
        exc, (AuthError, ForbiddenError, MissingManagementKeyError)
    )


class PolicyService:
    def __init__(self, client: OpenRouterClient, keys: KeysService) -> None:
        self._client = client
        self._keys = keys

    async def _list_policy_details(
        self, key: str, workspace_id: str | None
    ) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        items = await policies_api.list_policies(self._client, key, workspace_id)

        async def load_detail(
            item: dict[str, Any],
        ) -> tuple[dict[str, Any], dict[str, Any]]:
            try:
                detail = await policies_api.get_policy(
                    self._client, key, str(item["id"]), workspace_id
                )
            except AppError as exc:
                if _is_fatal_management_error(exc):
                    raise
                detail = {}
            return item, detail

        return await asyncio.gather(*(load_detail(item) for item in items))

    async def _find_policy_by_name(
        self, key: str, name: str, workspace_id: str | None
    ) -> dict[str, Any] | None:
        target = name.strip().lower()
        for item, detail in await self._list_policy_details(key, workspace_id):
            if str(item.get("name") or "").strip().lower() == target:
                return _normalize_policy(item, detail)
        return None

    async def check_read(self) -> None:
        key = require_management_key()
        workspace_id = await self._keys.resolve_workspace_id()
        await policies_api.list_policies(self._client, key, workspace_id)

    async def overview(self) -> dict[str, Any]:
        key = require_management_key()
        warnings: list[dict[str, str]] = []

        keys: list[dict[str, Any]] = []
        keys_error: str | None = None
        try:
            keys = await self._keys.list_keys()
        except AppError as exc:
            if _is_fatal_management_error(exc):
                raise
            keys_error = exc.message
            warnings.append(
                {
                    "code": "keys_unavailable",
                    "message": f"API keys could not be loaded: {exc.message}",
                }
            )

        workspace_id = await self._keys.resolve_workspace_id(keys)

        policies: list[dict[str, Any]] = []
        try:
            items_and_details = await self._list_policy_details(key, workspace_id)
            policies = [
                _normalize_policy(item, detail) for item, detail in items_and_details
            ]
        except AppError as exc:
            if _is_fatal_management_error(exc):
                raise
            warnings.append(
                {
                    "code": "policies_unavailable",
                    "message": f"Model & provider policies could not be loaded: {exc.message}",
                }
            )

        return {
            "policies": policies,
            "keys": keys,
            "workspace_id": workspace_id,
            "warnings": warnings,
            "keys_error": keys_error,
        }

    async def _put_policy(
        self,
        key: str,
        policy_id: str,
        name: str,
        allowed: list[str],
        key_hashes: list[str],
        current: dict[str, Any],
        workspace_id: str | None,
    ) -> dict[str, Any]:
        config: dict[str, Any] = {}
        existing_config = current.get("config")
        if isinstance(existing_config, dict):
            config.update(existing_config)
        config["allowed_providers"] = allowed
        body: dict[str, Any] = {
            "name": name,
            "config": config,
            "member_ids": [str(m) for m in (current.get("member_ids") or []) if m],
            "api_key_hashes": key_hashes,
        }
        if workspace_id:
            body["workspace_id"] = workspace_id
        return await policies_api.put_policy(self._client, key, policy_id, body)

    async def apply(
        self,
        *,
        policy_id: str | None = None,
        name: str | None = None,
        allowed_providers: list[str] | None = None,
        key_hashes: list[str] | None = None,
    ) -> dict[str, Any]:
        key = require_management_key()
        raw_policy_id = str(policy_id or "").strip() or None
        policy_name = str(name or "").strip()

        if not isinstance(allowed_providers, list):
            raise ValidationError(
                "allowed_providers_invalid", "Select at least one provider."
            )
        allowed = dedupe([str(p).strip() for p in allowed_providers if str(p).strip()])
        if not allowed:
            raise ValidationError(
                "allowed_providers_empty", "Select at least one provider."
            )

        if key_hashes is not None and not isinstance(key_hashes, list):
            raise ValidationError("key_hashes_invalid", "Invalid API key selection.")
        hashes = dedupe([str(h).strip() for h in (key_hashes or []) if str(h).strip()])
        if not hashes:
            raise ValidationError(
                "key_hashes_empty", "Select at least one API key to assign the policy to."
            )

        workspace_id = await self._keys.resolve_workspace_id()
        body_ws: dict[str, Any] = {"workspace_id": workspace_id} if workspace_id else {}

        created = False
        migrated = False
        response_payload: dict[str, Any] = {}
        current: dict[str, Any] | None = None

        if raw_policy_id:
            try:
                current = await policies_api.get_policy(
                    self._client, key, raw_policy_id, workspace_id
                )
            except NotFoundError as exc:
                raise NotFoundError(
                    "policy_not_found",
                    "The selected policy was not found.",
                    params={"policy_id": raw_policy_id},
                ) from exc

            if current.get("reference") == "legacy_mapping":
                legacy_ids: list[str] = []
                try:
                    for item, _detail in await self._list_policy_details(key, workspace_id):
                        if str(item.get("id")) == raw_policy_id:
                            legacy_ids = [
                                str(g) for g in (item.get("legacy_guardrail_ids") or []) if g
                            ]
                            break
                except AppError:
                    legacy_ids = []
                if legacy_ids:
                    await self._delete_legacy_guardrails(key, legacy_ids)
                    migrated = True
                raw_policy_id = None
            else:
                target_name = policy_name or str(current.get("name") or "").strip()
                target_name = target_name or DEFAULT_POLICY_NAME
                response_payload = await self._put_policy(
                    key,
                    raw_policy_id,
                    target_name,
                    allowed,
                    hashes,
                    current,
                    workspace_id,
                )

        if raw_policy_id is None:
            if migrated and current and not policy_name:
                policy_name = _clean_legacy_name(str(current.get("name") or "").strip())
            if not policy_name:
                policy_name = DEFAULT_POLICY_NAME

            existing_match: dict[str, Any] | None = None
            try:
                existing_match = await self._find_policy_by_name(
                    key, policy_name, workspace_id
                )
            except AppError:
                existing_match = None

            if (
                existing_match
                and existing_match.get("id")
                and not existing_match.get("is_legacy_mapped")
            ):
                matched_id = str(existing_match["id"])
                try:
                    matched_detail = await policies_api.get_policy(
                        self._client, key, matched_id, workspace_id
                    )
                except AppError:
                    matched_detail = {}
                response_payload = await self._put_policy(
                    key,
                    matched_id,
                    policy_name,
                    allowed,
                    hashes,
                    matched_detail,
                    workspace_id,
                )
                raw_policy_id = matched_id
                created = False
            else:
                body: dict[str, Any] = {
                    "name": policy_name,
                    "policy_type": "model_availability",
                    "config": {"allowed_providers": allowed},
                    "api_key_hashes": hashes,
                }
                body.update(body_ws)
                try:
                    response_payload = await policies_api.post_policy(
                        self._client, key, body
                    )
                    created = True
                except ConflictError:
                    existing = await self._find_policy_by_name(
                        key, policy_name, workspace_id
                    )
                    if not existing or not existing.get("id"):
                        raise
                    matched_id = str(existing["id"])
                    try:
                        matched_detail = await policies_api.get_policy(
                            self._client, key, matched_id, workspace_id
                        )
                    except AppError:
                        matched_detail = {}
                    response_payload = await self._put_policy(
                        key,
                        matched_id,
                        policy_name,
                        allowed,
                        hashes,
                        matched_detail,
                        workspace_id,
                    )
                    raw_policy_id = matched_id
                    created = False

        returned = (
            response_payload.get("data") if isinstance(response_payload, dict) else None
        )
        returned_policy = returned if isinstance(returned, dict) else {}
        if not raw_policy_id:
            raw_policy_id = _extract_policy_id(response_payload)
        if not raw_policy_id:
            raise AppError(
                "policy_id_missing",
                "OpenRouter did not return a policy id.",
                status_code=502,
                exit_code=5,
            )

        policy = {
            "id": raw_policy_id,
            "name": returned_policy.get("name") or policy_name or DEFAULT_POLICY_NAME,
            "allowed_providers": allowed,
            "api_key_hashes": hashes,
        }
        return {
            "policy": policy,
            "created": created,
            "migrated_from_legacy": migrated,
            "assigned_count": len(hashes),
            "assigned_key_hashes": hashes,
        }

    async def _delete_legacy_guardrails(
        self, key: str, guardrail_ids: list[str]
    ) -> list[str]:
        deleted: list[str] = []
        for guardrail_id in guardrail_ids:
            if not guardrail_id:
                continue
            await policies_api.delete_legacy_guardrail(self._client, key, guardrail_id)
            deleted.append(guardrail_id)
        return deleted

    async def delete(self, policy_id: str) -> dict[str, Any]:
        key = require_management_key()
        raw_policy_id = str(policy_id or "").strip()
        if not raw_policy_id:
            raise ValidationError("policy_id_missing", "No policy was provided.")

        workspace_id = await self._keys.resolve_workspace_id()
        legacy_ids: list[str] = []
        try:
            for item, detail in await self._list_policy_details(key, workspace_id):
                if str(item.get("id")) == raw_policy_id or str(detail.get("id")) == raw_policy_id:
                    legacy_ids = [
                        str(g) for g in (item.get("legacy_guardrail_ids") or []) if g
                    ]
                    break
        except AppError:
            legacy_ids = []

        if legacy_ids:
            deleted = await self._delete_legacy_guardrails(key, legacy_ids)
            return {"deleted": True, "legacy_guardrails_deleted": deleted}

        data = await policies_api.delete_policy(
            self._client, key, raw_policy_id, workspace_id
        )
        return {
            "deleted": bool(data) if isinstance(data, bool) else True,
            "legacy_guardrails_deleted": [],
        }
