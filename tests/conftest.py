from __future__ import annotations

from collections.abc import Iterator

import pytest

from openrouter_watch import secrets


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("OPENROUTER_WATCH_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("OPENROUTER_WATCH_DISABLE_KEYRING", "1")
    monkeypatch.delenv("OPENROUTER_MANAGEMENT_KEY", raising=False)
    yield


@pytest.fixture
def management_key() -> str:
    key = "sk-or-v1-test-management-key-123456"
    secrets.set_management_key(key)
    return key
