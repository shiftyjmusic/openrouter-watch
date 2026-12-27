from __future__ import annotations

from typing import Any

from .. import config


class QuickstartsService:
    def list_items(self) -> dict[str, Any]:
        return config.get_quickstarts()

    def set_items(self, items: list[Any]) -> dict[str, Any]:
        return config.set_quickstarts(items)

    def reset(self) -> dict[str, Any]:
        return config.reset_quickstarts()
