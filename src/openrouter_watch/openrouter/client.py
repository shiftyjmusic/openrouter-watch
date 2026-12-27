from __future__ import annotations

from typing import Any

import httpx

from ..errors import (
    AppError,
    AuthError,
    ConflictError,
    ForbiddenError,
    NetworkError,
    NotFoundError,
    UpstreamError,
)

API_BASE = "https://openrouter.ai/api/v1"
FRONTEND_BASE = "https://openrouter.ai/api/frontend/v1/public"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://openrouter.ai/",
}


def extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        text = (response.text or "").strip()
        return text[:300] if text else f"HTTP {response.status_code}"
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str) and error:
            return error
        if payload.get("message"):
            return str(payload["message"])
        detail = payload.get("detail")
        if isinstance(detail, str) and detail:
            return detail
    return f"HTTP {response.status_code}"


class OpenRouterClient:
    def __init__(
        self,
        *,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._timeout = timeout
        self._transport = transport
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self._timeout, connect=10.0),
                headers=BROWSER_HEADERS,
                follow_redirects=True,
                transport=self._transport,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        auth_token: str | None = None,
    ) -> httpx.Response:
        headers: dict[str, str] = {}
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        kwargs: dict[str, Any] = {"params": params, "headers": headers}
        if json_body is not None:
            kwargs["json"] = json_body
        try:
            return await self.client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise NetworkError(f"OpenRouter is not reachable: {exc}") from exc

    async def get_json(self, url: str, *, params: dict[str, Any] | None = None) -> Any:
        response = await self.request("GET", url, params=params)
        if response.status_code == 404:
            raise NotFoundError("not_found", extract_error_message(response))
        if response.status_code >= 400:
            raise UpstreamError(
                "upstream_error",
                extract_error_message(response),
                params={"status": response.status_code},
            )
        try:
            return response.json()
        except ValueError as exc:
            raise UpstreamError(
                "invalid_response", "OpenRouter returned an invalid JSON response."
            ) from exc

    async def get_optional_json(
        self, url: str, *, params: dict[str, Any] | None = None
    ) -> Any | None:
        try:
            response = await self.request("GET", url, params=params)
        except AppError:
            return None
        if response.status_code != 200:
            return None
        try:
            return response.json()
        except ValueError:
            return None

    async def get_optional_data(
        self, url: str, *, params: dict[str, Any] | None = None
    ) -> Any | None:
        payload = await self.get_optional_json(url, params=params)
        if isinstance(payload, dict):
            return payload.get("data")
        return None

    async def management(
        self,
        method: str,
        path: str,
        *,
        key: str,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> dict[str, Any]:
        response = await self.request(
            method,
            f"{API_BASE}{path}",
            params=params,
            json_body=json_body,
            auth_token=key,
        )
        if response.status_code == 401:
            raise AuthError(
                "management_key_invalid",
                "Management key was rejected by OpenRouter (401).",
            )
        if response.status_code == 403:
            raise ForbiddenError(
                "management_forbidden",
                extract_error_message(response),
            )
        if response.status_code == 404:
            raise NotFoundError("not_found", extract_error_message(response))
        if response.status_code == 409:
            raise ConflictError("conflict", extract_error_message(response))
        if response.status_code >= 400:
            raise UpstreamError(
                "management_error",
                extract_error_message(response),
                params={"status": response.status_code},
            )
        if response.status_code == 204 or not response.content:
            return {}
        try:
            payload = response.json()
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}
