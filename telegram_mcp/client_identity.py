# Modified for Telegram MCP Desktop.
"""Resolve the Telethon device identity used when connecting to Telegram.

These values are what Telegram shows in Settings > Devices (active sessions).
When they are not provided, Telethon falls back to the host platform (for
example ``arm64``), and because the values are re-sent on every connection,
a long-running server would otherwise overwrite the name chosen during login
on each reconnect. Making them configurable keeps a stable, recognisable name.
"""

import json
import os
import random
from pathlib import Path
from typing import Any

from telethon import TelegramClient

# Maps the Telethon constructor keyword to the environment variable that sets it.
_DEVICE_ENV = {
    "device_model": "TELEGRAM_DEVICE_MODEL",
    "system_version": "TELEGRAM_SYSTEM_VERSION",
    "app_version": "TELEGRAM_APP_VERSION",
    "lang_code": "TELEGRAM_LANG_CODE",
    "system_lang_code": "TELEGRAM_SYSTEM_LANG_CODE",
}


def client_identity_kwargs() -> dict:
    """Return TelegramClient device kwargs derived from the environment.

    Only variables that are set to a non-empty value are included, so unset
    ones keep Telethon's own defaults.
    """
    kwargs = {}
    for kwarg, env_var in _DEVICE_ENV.items():
        value = os.environ.get(env_var)
        if value:
            kwargs[kwarg] = value
    return kwargs


_DESKTOP_FIELDS = (*_DEVICE_ENV, "lang_pack")
_DESKTOP_LANG_PACK = "tdesktop"


def desktop_mode_enabled() -> bool:
    return os.getenv("TELEGRAM_DESKTOP_MODE") == "1"


def desktop_api_pair() -> tuple[int, str]:
    """Используем одну пару Desktop из закреплённого OpenTele."""
    # Use bundled constants only. Suppress optional version lookups on import.
    os.environ["OPENTELE_NO_FETCH"] = "1"
    from opentele2.api import API

    expected = (API.TelegramDesktop.api_id, API.TelegramDesktop.api_hash)
    configured_id = os.getenv("TELEGRAM_API_ID")
    configured_hash = os.getenv("TELEGRAM_API_HASH")
    if configured_id or configured_hash:
        try:
            configured = (int(configured_id or ""), configured_hash)
        except ValueError:
            raise ValueError("TELEGRAM_API_ID должен быть целым числом.") from None
        if configured != expected:
            raise ValueError(
                "Для Desktop укажите пару Telegram Desktop или оставьте обе переменные пустыми."
            )
    return expected


def generate_desktop_profile() -> dict[str, str]:
    """Создаём профиль устройства один раз при входе."""
    from .desktop_devices import APP_VERSIONS, SYSTEMS

    system = random.choices(["windows", "macos", "linux"], weights=[87, 10, 3])[0]
    models, versions = SYSTEMS[system]
    return {
        "device_model": random.choice(models),
        "system_version": random.choice(versions),
        "app_version": random.choice(APP_VERSIONS),
        "lang_code": os.getenv("TELEGRAM_LANG_CODE") or "en",
        "system_lang_code": os.getenv("TELEGRAM_SYSTEM_LANG_CODE") or "en-US",
        "lang_pack": _DESKTOP_LANG_PACK,
    }


def desktop_session_path(session: str | Path) -> Path:
    path = Path(session).expanduser()
    if not path.name.endswith(".session"):
        path = path.with_name(f"{path.name}.session")
    return path


def desktop_profile_path(session: Path) -> Path:
    return session.with_name(f"{session.name}.profile.json")


def load_desktop_profile(session: Path) -> dict[str, str]:
    """Проверяем пару файлов до открытия SQLite и подключения."""
    if not session.is_file():
        raise ValueError(f"Сессия {session} отсутствует. Выполните вход с --session-file.")
    path = desktop_profile_path(session)
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(f"Профиль {path} недоступен. Проверьте файлы входа.") from None
    if (
        not isinstance(profile, dict)
        or set(profile) != set(_DESKTOP_FIELDS)
        or any(not isinstance(value, str) or not value.strip() for value in profile.values())
        or profile["lang_pack"] != _DESKTOP_LANG_PACK
    ):
        raise ValueError(f"Профиль {path} должен содержать параметры Telegram Desktop.")
    return profile


class DesktopTelegramClient(TelegramClient):
    """Передаём lang_pack вместе с профилем при каждом InitConnectionRequest."""

    def __init__(self, *, lang_pack: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._init_request.lang_pack = lang_pack
