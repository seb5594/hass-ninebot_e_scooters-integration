"""Try the key of a newer Xiaomi scooter before the config flow stores it.

Like flow_pairing.py this uses a connection of its own and no coordinator.
"""

from __future__ import annotations

from enum import Enum, auto
import logging

from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from ..helpers.utilities import TIMEOUT_ERRORS
from ..protocols.miot.link import LoginRefused, MiotLink, MiotLinkError
from .constants import REFUSALS_UNTIL_KEY_IS_WRONG
from .errors import ScooterConnectionError
from .flow_pairing import async_connect_once, async_hang_up

_LOGGER = logging.getLogger(__name__)


class KeyCheck(Enum):
    """What the scooter said about a key."""

    ACCEPTED = auto()
    REFUSED = auto()
    # Out of range, switched to another app or just waking up: no verdict on the key.
    UNREACHABLE = auto()


async def async_check_login_key(
    hass: HomeAssistant, address: str, name: str, login_key: bytes
) -> KeyCheck:
    """Log in with the key; a refusal only counts if the scooter repeats it."""
    verdict = KeyCheck.UNREACHABLE
    for _attempt in range(REFUSALS_UNTIL_KEY_IS_WRONG):
        verdict = await _async_log_in(hass, address, name, login_key)
        if verdict is not KeyCheck.REFUSED:
            break
    return verdict


async def _async_log_in(hass: HomeAssistant, address: str, name: str, login_key: bytes) -> KeyCheck:
    # Signing in took a while, so the device known from the start of the dialog may be outdated.
    ble_device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if ble_device is None:
        return KeyCheck.UNREACHABLE
    try:
        client = await async_connect_once(ble_device, name)
        link = MiotLink(client, login_key)
        try:
            await link.async_open()
        finally:
            link.close()
            await async_hang_up(client)
    except LoginRefused:
        return KeyCheck.REFUSED
    except (ScooterConnectionError, MiotLinkError, BleakError, *TIMEOUT_ERRORS) as err:
        _LOGGER.debug("Could not try the key on the scooter: %s", type(err).__name__)
        return KeyCheck.UNREACHABLE
    return KeyCheck.ACCEPTED
