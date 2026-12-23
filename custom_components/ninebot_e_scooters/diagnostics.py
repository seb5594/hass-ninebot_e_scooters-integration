"""Privacy-aware, JSON-safe diagnostics for the Ninebot E-Scooters integration."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .helpers.compat import async_redact_data
from .const import CONF_LOGIN_KEY, CONF_POLL_INTERVAL
from .coordinator import ScooterCoordinator

# A list/set of field names, NOT a dict mapping fields to string replacements:
# HA's helper treats mapping values as callable redaction functions.
TO_REDACT = (
    "address", "serial", "app_key", CONF_LOGIN_KEY, "bluetooth_name", "device_name", "title",
    "last_bluez_path", "last_seen_scanner_source", "connected_scanner_source", "scanner_source",
)
REDACTED = "**REDACTED**"
# Error texts name the scooter or a proxy as AA:BB:CC:DD:EE:FF, BlueZ paths as AA_BB_CC_DD_EE_FF.
BLUETOOTH_ADDRESS = re.compile(r"(?:[0-9A-F]{2}[:_-]){5}[0-9A-F]{2}", re.IGNORECASE)


def _redact_texts(value: Any, scooter_name: str) -> Any:
    """Remove Bluetooth addresses and the scooter's name from texts at any depth."""
    if isinstance(value, dict):
        return {key: _redact_texts(item, scooter_name) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_texts(item, scooter_name) for item in value]
    if not isinstance(value, str):
        return value
    value = BLUETOOTH_ADDRESS.sub(REDACTED, value)
    # The name ends with digits of the serial number.
    return value.replace(scooter_name, REDACTED) if scooter_name else value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry[ScooterCoordinator],
) -> dict[str, Any]:
    """Return serializable, redacted diagnostics without initiating Bluetooth I/O.

    A half-loaded config entry is also supported so diagnostics stay available
    when setting up GATT or authenticating a stored key failed.
    """
    coordinator = getattr(entry, "runtime_data", None)
    diagnostics: dict[str, Any] = {}
    services: list[str] = []
    if coordinator is not None:
        diagnostics = dict(coordinator.diagnostics)
        services = list(getattr(coordinator, "_last_services", ()))
        # Scanner identifiers can also be dictionary keys, outside HA's field redaction.
        for name in ("scanner_short_disconnects", "scanner_retry_cooldown_remaining_s"):
            if isinstance(diagnostics.get(name), dict):
                diagnostics[name] = {
                    f"scanner_{index}": value
                    for index, value in enumerate(diagnostics[name].values(), start=1)
                }
        diagnostics = _redact_texts(diagnostics, entry.data.get("bluetooth_name", entry.title))

    return {
        "diagnostics_schema": 2,
        "legacy_m365_nus_present": any(
            "6e400001-b5a3-f393-e0a9-e50e24dcca9e" in service
            for service in services
        ),
        "entry": async_redact_data(
            {
                "title": entry.title,
                "data": dict(entry.data),
                "options": {
                    CONF_POLL_INTERVAL: entry.options.get(CONF_POLL_INTERVAL),
                },
            },
            TO_REDACT,
        ),
        "coordinator": async_redact_data(diagnostics, TO_REDACT),
    }
