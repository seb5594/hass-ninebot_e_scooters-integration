"""Errors shared by BLE session components."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError

from ..const import DOMAIN
from ..helpers.compat import error_translation


class ScooterConnectionError(HomeAssistantError):
    """Raised when a scooter session cannot complete an operation."""


# Whoever pressed the button sees these in a popup, translated by the same keys under
# "exceptions" in strings.json. The log and older releases show the text below.
CONTROL_ERRORS = {
    "control_not_verified": "This control has not been verified for the recognised scooter model.",
    "control_not_ready": "The scooter has to be connected, switched on and standing still.",
    "scooter_moving": "The scooter is moving or did not report its speed.",
    "setting_unknown": "The scooter has not reported the current setting yet. Try again in a moment.",
    "no_bluetooth_signal": "There is no current Bluetooth signal from the scooter. Nothing was changed.",
    "command_not_accepted": "The scooter did not accept the command.",
    "command_not_confirmed": "The command was sent, but the scooter did not confirm the change.",
}


def control_error(key: str) -> ScooterConnectionError:
    """The error for a command that was refused or not confirmed."""
    return ScooterConnectionError(CONTROL_ERRORS[key], **error_translation(DOMAIN, key))
