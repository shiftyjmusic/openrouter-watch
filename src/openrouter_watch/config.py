from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any

import platformdirs

from .defaults import DEFAULT_QUICKSTARTS

APP_NAME = "openrouter-watch"
_CONFIG_LOCK = Lock()


def get_config_dir() -> Path:
    override = os.environ.get("OPENROUTER_WATCH_CONFIG_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path(platformdirs.user_config_dir(APP_NAME, appauthor=False))


def get_config_path() -> Path:
    return get_config_dir() / "config.json"


def load_config() -> dict[str, Any]:
    path = get_config_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_config(data: dict[str, Any]) -> None:
    path = get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _normalize_quickstart(item: Any) -> dict[str, str] | None:
    if isinstance(item, str):
        model_id = item.strip()
        return {"modelId": model_id, "label": model_id} if model_id else None
    if not isinstance(item, dict):
        return None
    model_id = str(item.get("modelId") or item.get("model_id") or "").strip()
    if not model_id:
        return None
    label = str(item.get("label") or "").strip() or model_id
    return {"modelId": model_id, "label": label}


def normalize_quickstarts(items: list[Any]) -> list[dict[str, str]]:
    seen: set[str] = set()
    normalized: list[dict[str, str]] = []
    for item in items:
        entry = _normalize_quickstart(item)
        if entry is None or entry["modelId"] in seen:
            continue
        seen.add(entry["modelId"])
        normalized.append(entry)
    return normalized


def get_quickstarts() -> dict[str, Any]:
    data = load_config()
    raw = data.get("quickstarts")
    if isinstance(raw, list):
        return {"items": normalize_quickstarts(raw), "customized": True}
    return {"items": normalize_quickstarts(list(DEFAULT_QUICKSTARTS)), "customized": False}


def set_quickstarts(items: list[Any]) -> dict[str, Any]:
    normalized = normalize_quickstarts(items)
    with _CONFIG_LOCK:
        data = load_config()
        data["quickstarts"] = normalized
        save_config(data)
    return {"items": normalized, "customized": True}


def reset_quickstarts() -> dict[str, Any]:
    with _CONFIG_LOCK:
        data = load_config()
        data.pop("quickstarts", None)
        save_config(data)
    return get_quickstarts()
