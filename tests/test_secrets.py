from __future__ import annotations

import pytest

from openrouter_watch import config, secrets


def test_fallback_storage_roundtrip() -> None:
    assert secrets.get_management_key_status() == {
        "configured": False,
        "masked": None,
        "storage": None,
    }

    key = "sk-or-v1-test-management-key-123456"
    secrets.set_management_key(key)

    assert secrets.get_management_key() == key
    status = secrets.get_management_key_status()
    assert status == {
        "configured": True,
        "masked": "sk-or-v…3456",
        "storage": "file",
    }
    credentials_path = config.get_config_dir() / "credentials.json"
    assert credentials_path.is_file()

    secrets.delete_management_key()
    assert secrets.get_management_key() is None
    assert not credentials_path.exists()


def test_masks_short_keys() -> None:
    assert secrets.mask_key("short-key") == "sh…ey"
    assert secrets.mask_key(None) is None


def test_env_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    secrets.set_management_key("sk-or-v1-file-key-123456")
    monkeypatch.setenv("OPENROUTER_MANAGEMENT_KEY", "sk-or-v1-env-key-999999")
    key, storage = secrets.get_management_key_with_storage()
    assert key == "sk-or-v1-env-key-999999"
    assert storage == "env"


def test_keyring_is_preferred_when_available(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_WATCH_DISABLE_KEYRING", raising=False)
    monkeypatch.setattr(secrets, "_keyring_usable", lambda: True)
    store: dict[tuple[str, str], str] = {}

    monkeypatch.setattr(
        secrets.keyring,
        "get_password",
        lambda service, account: store.get((service, account)),
    )
    monkeypatch.setattr(
        secrets.keyring,
        "set_password",
        lambda service, account, value: store.__setitem__((service, account), value),
    )
    monkeypatch.setattr(
        secrets.keyring,
        "delete_password",
        lambda service, account: store.pop((service, account), None),
    )

    key = "sk-or-v1-keyring-key-123456"
    secrets.set_management_key(key)
    assert secrets.get_management_key_with_storage() == (key, "keyring")
    assert not (config.get_config_dir() / "credentials.json").exists()

    secrets.delete_management_key()
    assert secrets.get_management_key() is None
