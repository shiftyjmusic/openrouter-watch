from __future__ import annotations

import importlib
import os
import socket
import threading
import time
import webbrowser
from typing import Any

from . import __version__

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8788
PORT_SEARCH_RANGE = 20


def _port_available(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def resolve_port(host: str, requested: int) -> int:
    for candidate in range(requested, requested + PORT_SEARCH_RANGE):
        if _port_available(host, candidate):
            return candidate
    raise SystemExit(
        f"No free port found in range {requested}-{requested + PORT_SEARCH_RANGE - 1} on {host}. "
        "Pass a different port with --port."
    )


def _start_desktop_window(url: str) -> bool:
    try:
        webview_mod: Any = importlib.import_module("webview")
    except ImportError:
        return False

    import uvicorn

    from .app import create_app

    parsed = url.split("://", 1)[1]
    host_port = parsed.split("/", 1)[0]
    host, port_text = host_port.rsplit(":", 1)
    config = uvicorn.Config(create_app(), host=host, port=int(port_text), log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and thread.is_alive() and time.time() < deadline:
        time.sleep(0.05)

    webview_mod.create_window("OpenRouter Watch", url, width=1280, height=900)
    webview_mod.start()
    server.should_exit = True
    thread.join(timeout=5)
    return True


def run_server(
    *,
    host: str | None = None,
    port: int | None = None,
    no_browser: bool = False,
    desktop: bool = False,
) -> None:
    resolved_host = host or os.environ.get("OPENROUTER_WATCH_HOST", DEFAULT_HOST)
    requested_port = port or int(os.environ.get("OPENROUTER_WATCH_PORT", DEFAULT_PORT))
    bind_port = resolve_port(resolved_host, requested_port)
    if bind_port != requested_port:
        print(f"Port {requested_port} is busy - using port {bind_port}.")
    url = f"http://{resolved_host}:{bind_port}"
    print(f"OpenRouter Watch {__version__} -> {url}")

    if desktop and _start_desktop_window(url):
        return
    if desktop:
        print(
            "pywebview is not installed - falling back to the browser. "
            "Install it with: pip install \"openrouter-watch[desktop]\""
        )

    import uvicorn

    from .app import create_app

    env_no_browser = os.environ.get("OPENROUTER_WATCH_NO_BROWSER", "").lower() in {
        "1",
        "true",
        "yes",
    }
    if not no_browser and not env_no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(), host=resolved_host, port=bind_port, log_level="info")
