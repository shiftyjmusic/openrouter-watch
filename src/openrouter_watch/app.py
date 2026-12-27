from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .api import api_router
from .errors import AppError
from .openrouter.client import OpenRouterClient
from .services import Services, create_services

WEB_DIR = Path(__file__).resolve().parent / "web"

_DEFAULT_ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1", "testserver"}
_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

_CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

_MISSING_FRONTEND_HTML = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>OpenRouter Watch</title></head>
<body style="font-family: system-ui, sans-serif; padding: 2rem;">
<h1>OpenRouter Watch</h1>
<p>The frontend has not been built yet. Run <code>npm install &amp;&amp; npm run build</code> in the
<code>web/</code> directory, then restart the server.</p>
</body>
</html>
"""


def _apply_security_headers(response: Response) -> None:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", _CONTENT_SECURITY_POLICY)


def _json_error(status_code: int, code: str, message: str) -> JSONResponse:
    response = JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )
    _apply_security_headers(response)
    response.headers["Cache-Control"] = "no-store"
    return response


def _hostname_from_header(value: str) -> str:
    return (urlsplit(f"//{value}").hostname or "").lower()


def create_app(
    client: OpenRouterClient | None = None,
    *,
    allowed_hosts: set[str] | None = None,
) -> FastAPI:
    owned_client = client is None
    router_client = client or OpenRouterClient()
    services: Services = create_services(router_client)
    allowed = {host.lower() for host in _DEFAULT_ALLOWED_HOSTS}
    if allowed_hosts:
        allowed |= {host.lower() for host in allowed_hosts}

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if owned_client:
                await router_client.aclose()

    app = FastAPI(
        title="OpenRouter Watch",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.services = services

    async def security_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        host_header = request.headers.get("host", "")
        hostname = _hostname_from_header(host_header)
        if not hostname or hostname not in allowed:
            return _json_error(403, "forbidden_host", "Host is not allowed.")

        origin = request.headers.get("origin")
        if origin:
            parsed = urlsplit(origin)
            origin_host = (parsed.hostname or "").lower()
            if parsed.scheme not in {"http", "https"} or origin_host not in allowed:
                return _json_error(403, "forbidden_origin", "Origin is not allowed.")

        if request.method.upper() in _MUTATING_METHODS:
            if request.headers.get("x-openrouter-watch") != "1":
                return _json_error(
                    403,
                    "csrf_header_missing",
                    "Missing required X-OpenRouter-Watch header.",
                )

        response = await call_next(request)
        _apply_security_headers(response)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    app.middleware("http")(security_middleware)

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        response = JSONResponse(status_code=exc.status_code, content=exc.to_payload())
        _apply_security_headers(response)
        return response

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        messages: list[str] = []
        for error in exc.errors():
            raw_loc = error.get("loc", ())
            location = ".".join(
                str(part) for part in raw_loc if part not in {"body", "query", "path"}
            )
            message = str(error.get("msg") or "Invalid value")
            messages.append(f"{location}: {message}" if location else message)
        response = JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "; ".join(messages) or "Invalid request.",
                }
            },
        )
        _apply_security_headers(response)
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "http_error"
        message = str(exc.detail) if exc.detail else "Request failed."
        response = JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": code, "message": message}},
        )
        _apply_security_headers(response)
        return response

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    app.include_router(api_router)

    assets_dir = WEB_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/", include_in_schema=False)
    async def index() -> Response:
        return _serve_index()

    @app.get("/{path:path}", include_in_schema=False)
    async def spa_fallback(path: str) -> Response:
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        if path:
            candidate = (WEB_DIR / path).resolve()
            try:
                candidate.relative_to(WEB_DIR.resolve())
            except ValueError:
                raise HTTPException(status_code=404, detail="Not Found") from None
            if candidate.is_file():
                return FileResponse(candidate)
        return _serve_index()

    return app


def _serve_index() -> Response:
    index_file = WEB_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return HTMLResponse(_MISSING_FRONTEND_HTML, status_code=503)
