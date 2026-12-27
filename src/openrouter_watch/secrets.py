from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

import keyring
from keyring.errors import KeyringError

from .config import get_config_dir

SERVICE_NAME = "openrouter-watch"
ACCOUNT_NAME = "management-key"
ENV_VAR = "OPENROUTER_MANAGEMENT_KEY"

StorageKind = Literal["env", "keyring", "file"]


def _fallback_path() -> Path:
    return get_config_dir() / "credentials.json"


def _keyring_disabled() -> bool:
    return os.environ.get("OPENROUTER_WATCH_DISABLE_KEYRING", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def _keyring_usable() -> bool:
    if _keyring_disabled():
        return False
    try:
        backend = keyring.get_keyring()
    except Exception:
        return False
    name = type(backend).__name__.lower()
    module = type(backend).__module__.lower()
    return not any(token in name or token in module for token in ("fail", "null"))


def _read_fallback() -> str | None:
    path = _fallback_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if isinstance(data, dict):
        value = str(data.get("management_key") or "").strip()
        return value or None
    return None


def _write_fallback(key: str) -> None:
    path = _fallback_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"management_key": key}) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _delete_fallback() -> None:
    try:
        _fallback_path().unlink()
    except OSError:
        pass


def get_management_key_with_storage() -> tuple[str | None, StorageKind | None]:
    env_key = os.environ.get(ENV_VAR, "").strip()
    if env_key:
        return env_key, "env"
    if _keyring_usable():
        try:
            value = keyring.get_password(SERVICE_NAME, ACCOUNT_NAME)
        except KeyringError:
            value = None
        except Exception:
            value = None
        if value and value.strip():
            return value.strip(), "keyring"
    fallback = _read_fallback()
    if fallback:
        return fallback, "file"
    return None, None


def get_management_key() -> str | None:
    key, _ = get_management_key_with_storage()
    return key


def set_management_key(key: str) -> None:
    cleaned = key.strip()
    if not cleaned:
        raise ValueError("Management key must not be empty.")
    stored = False
    if _keyring_usable():
        try:
            keyring.set_password(SERVICE_NAME, ACCOUNT_NAME, cleaned)
            stored = True
        except Exception:
            stored = False
    if stored:
        _delete_fallback()
    else:
        _write_fallback(cleaned)


def delete_management_key() -> None:
    if _keyring_usable():
        try:
            keyring.delete_password(SERVICE_NAME, ACCOUNT_NAME)
        except Exception:
            pass
    _delete_fallback()


def mask_key(key: str | None) -> str | None:
    if not key:
        return None
    if len(key) <= 10:
        return key[:2] + "…" + key[-2:]
    return key[:7] + "…" + key[-4:]


def get_management_key_status() -> dict[str, Any]:
    key, storage = get_management_key_with_storage()
    return {
        "configured": bool(key),
        "masked": mask_key(key),
        "storage": storage,
    }
