# Modified for Telegram MCP Desktop.
import json

import pytest
from telethon.sessions import MemorySession

from telegram_mcp.client_identity import (
    DesktopTelegramClient,
    client_identity_kwargs,
    desktop_api_pair,
    desktop_profile_path,
    generate_desktop_profile,
)


def _clear_device_env(monkeypatch):
    for key in (
        "TELEGRAM_DEVICE_MODEL",
        "TELEGRAM_SYSTEM_VERSION",
        "TELEGRAM_APP_VERSION",
        "TELEGRAM_LANG_CODE",
        "TELEGRAM_SYSTEM_LANG_CODE",
    ):
        monkeypatch.delenv(key, raising=False)


def test_client_identity_kwargs_empty_when_unset(monkeypatch):
    _clear_device_env(monkeypatch)

    assert client_identity_kwargs() == {}


def test_client_identity_kwargs_maps_all_variables(monkeypatch):
    _clear_device_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_DEVICE_MODEL", "Telegram MCP")
    monkeypatch.setenv("TELEGRAM_SYSTEM_VERSION", "2.0")
    monkeypatch.setenv("TELEGRAM_APP_VERSION", "3.1")
    monkeypatch.setenv("TELEGRAM_LANG_CODE", "en")
    monkeypatch.setenv("TELEGRAM_SYSTEM_LANG_CODE", "en")

    assert client_identity_kwargs() == {
        "device_model": "Telegram MCP",
        "system_version": "2.0",
        "app_version": "3.1",
        "lang_code": "en",
        "system_lang_code": "en",
    }


def test_client_identity_kwargs_ignores_empty_values(monkeypatch):
    _clear_device_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_DEVICE_MODEL", "Telegram MCP")
    monkeypatch.setenv("TELEGRAM_SYSTEM_VERSION", "")

    assert client_identity_kwargs() == {"device_model": "Telegram MCP"}


def test_saved_desktop_profile_is_reused(monkeypatch, tmp_path):
    from telegram_mcp import runtime

    _clear_device_env(monkeypatch)
    monkeypatch.delenv("TELEGRAM_API_ID")
    monkeypatch.delenv("TELEGRAM_API_HASH")
    monkeypatch.setenv("TELEGRAM_DESKTOP_MODE", "1")
    api_id, api_hash = runtime._require_api_credentials()
    monkeypatch.setattr(runtime, "TELEGRAM_API_ID", api_id)
    monkeypatch.setattr(runtime, "TELEGRAM_API_HASH", api_hash)

    profile = generate_desktop_profile()
    session = tmp_path / "account.session"
    session.touch()
    desktop_profile_path(session).write_text(json.dumps(profile), encoding="utf-8")
    monkeypatch.setenv("TELEGRAM_DEVICE_MODEL", "Ignored")

    first = DesktopTelegramClient(
        session=MemorySession(), api_id=api_id, api_hash=api_hash, **profile
    )
    reopened = runtime._build_client(str(session), "default")
    try:
        assert reopened._init_request.api_id == first._init_request.api_id
        for field in profile:
            assert getattr(reopened._init_request, field) == getattr(first._init_request, field)
        assert reopened._init_request.lang_pack == "tdesktop"
    finally:
        reopened.session.close()


def test_desktop_mode_rejects_missing_profile_before_connecting(monkeypatch, tmp_path):
    from telegram_mcp import runtime

    monkeypatch.setenv("TELEGRAM_DESKTOP_MODE", "1")
    session = tmp_path / "account.session"
    session.touch()

    with pytest.raises(SystemExit, match="Профиль .* недоступен"):
        runtime._build_client(str(session), "default")


def test_desktop_mode_acquires_only_the_opentele_pair(monkeypatch):
    monkeypatch.setenv("OPENTELE_NO_FETCH", "1")
    from opentele2.api import API

    monkeypatch.delenv("TELEGRAM_API_ID")
    monkeypatch.delenv("TELEGRAM_API_HASH")
    assert desktop_api_pair() == (API.TelegramDesktop.api_id, API.TelegramDesktop.api_hash)
    monkeypatch.setenv("TELEGRAM_API_ID", str(API.TelegramDesktop.api_id))
    monkeypatch.setenv("TELEGRAM_API_HASH", "wrong")
    with pytest.raises(ValueError, match="пару Telegram Desktop"):
        desktop_api_pair()


@pytest.mark.parametrize("system", ["windows", "macos", "linux"])
def test_profile_uses_matching_desktop_catalog(monkeypatch, system):
    from telegram_mcp.desktop_devices import APP_VERSIONS, SYSTEMS

    monkeypatch.setattr("telegram_mcp.client_identity.random.choices", lambda *a, **k: [system])
    monkeypatch.setenv("TELEGRAM_LANG_CODE", "fr")
    monkeypatch.setenv("TELEGRAM_SYSTEM_LANG_CODE", "fr-FR")
    profile = generate_desktop_profile()
    models, versions = SYSTEMS[system]
    assert profile["device_model"] in models
    assert profile["system_version"] in versions
    assert profile["app_version"] in APP_VERSIONS
    assert profile["lang_pack"] == "tdesktop"
    assert profile["lang_code"] == "fr"
    assert profile["system_lang_code"] == "fr-FR"
