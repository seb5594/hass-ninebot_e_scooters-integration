"""Repairs notice for a scooter that a local BlueZ adapter cannot keep connected.

Some scooters (the E2 Pro) also offer HID over GATT and refuse every pairing
request. BlueZ's input plugin asks for one right after connecting, so the
kernel drops the link before the services are read. The integration cannot
change that; the owner can use an ESPHome proxy or turn off LEAutoSecurity.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from ..const import DOMAIN


def link_security_issue_id(entry_id: str) -> str:
    """One notice per config entry."""
    return f"bluez_link_security_{entry_id}"


def is_link_security_refusal(err: BaseException, bluez_path: str | None) -> bool:
    """A link through a local BlueZ adapter that dropped while it was set up."""
    return bluez_path is not None and "disconnected" in str(err).lower()


def raise_link_security_issue(hass: HomeAssistant, entry_id: str, name: str) -> None:
    """Explain why the scooter keeps disconnecting and how to fix it."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        link_security_issue_id(entry_id),
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="bluez_link_security",
        translation_placeholders={"name": name},
    )


def clear_link_security_issue(hass: HomeAssistant, entry_id: str) -> None:
    """The scooter delivered readings, so the connection path works."""
    ir.async_delete_issue(hass, DOMAIN, link_security_issue_id(entry_id))
