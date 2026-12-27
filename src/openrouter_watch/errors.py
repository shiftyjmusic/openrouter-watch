from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Structured application error shared by HTTP API and CLI."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 400,
        exit_code: int = 1,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.exit_code = exit_code
        self.params = params or {}

    def to_payload(self) -> dict[str, Any]:
        error: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.params:
            error["params"] = self.params
        return {"error": error}


class ValidationError(AppError):
    def __init__(
        self,
        code: str = "validation_error",
        message: str = "Invalid request.",
        *,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=422, exit_code=2, params=params)


class AuthError(AppError):
    def __init__(
        self,
        code: str = "auth_error",
        message: str = "Authentication failed.",
        *,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=401, exit_code=3, params=params)


class ForbiddenError(AppError):
    def __init__(
        self,
        code: str = "forbidden",
        message: str = "Operation is not allowed.",
        *,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=403, exit_code=3, params=params)


class MissingManagementKeyError(AppError):
    def __init__(self) -> None:
        super().__init__(
            "management_key_missing",
            "No OpenRouter Management API key is configured.",
            status_code=400,
            exit_code=3,
        )


class NotFoundError(AppError):
    def __init__(
        self,
        code: str = "not_found",
        message: str = "Resource not found.",
        *,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=404, exit_code=4, params=params)


class ConflictError(AppError):
    def __init__(
        self,
        code: str = "conflict",
        message: str = "Resource conflict.",
        *,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=409, exit_code=1, params=params)


class UpstreamError(AppError):
    def __init__(
        self,
        code: str = "upstream_error",
        message: str = "OpenRouter request failed.",
        *,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code, message, status_code=502, exit_code=5, params=params)


class NetworkError(UpstreamError):
    def __init__(self, message: str = "OpenRouter is not reachable.") -> None:
        super().__init__("network_error", message)
