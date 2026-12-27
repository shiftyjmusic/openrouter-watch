from __future__ import annotations

from typing import Any

from .. import secrets
from ..errors import MissingManagementKeyError


def to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if result != result:  # NaN
        return None
    return result


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def require_management_key() -> str:
    key = secrets.get_management_key()
    if not key:
        raise MissingManagementKeyError()
    return key
