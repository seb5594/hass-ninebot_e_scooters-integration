"""Sessions with newer Xiaomi scooters, which ask for the key of their owner.

They differ from every other family in two ways. They advertise and answer even while they
are switched off, but only with the values from the moment that happened. And whoever is
connected keeps everybody else out, including the Mi Home app of the owner. So a link is
held only while the readings move; a scooter at rest gets a short visit now and then.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from typing import Any

from bleak.exc import BleakError

from ..helpers.utilities import TIMEOUT_ERRORS, UTC
from ..protocols.data import ScooterData
from ..protocols.gatt import describe_characteristics
from ..protocols.miot.frames import PropertyReply, PropertyStatus
from ..protocols.miot.link import LoginRefused, MiotLink, MiotLinkError
from ..protocols.miot.properties import PropertyMap, PropertySpec
from .constants import GATT_RETRY_COOLDOWN, REFUSALS_UNTIL_KEY_IS_WRONG, VISIT_INTERVAL
from .errors import ScooterConnectionError

_LOGGER = logging.getLogger(__name__)

# Two readings of a running scooter can be identical for well over 20 seconds.
STANDSTILL_AFTER = 60.0

OPTIONAL_READ_INTERVAL = 60.0
# Versions and the serial number; a firmware update may change them.
STATIC_READ_INTERVAL = 24 * 3600.0
UNKNOWN_PROPERTY_INTERVAL = 3600.0

LINK_ERRORS = (BleakError, MiotLinkError, *TIMEOUT_ERRORS)


class MiotMixin:
    """Key login, read schedule and link policy on the coordinator session."""

    async def _async_ensure_miot_session(self) -> None:
        """Connect and log in; the owner's key replaces every pairing and button press."""
        ble_device = self._take_advertised_device()
        if self._login_key is None:
            self._ask_owner_for_key()
            raise ScooterConnectionError("The key from the owner's Xiaomi account is missing")
        self._stage = "xiaomi_gatt_connect"
        self._gatt_attempt_active = True
        try:
            self._client = client = await self._async_establish_client(ble_device)
            self._last_services = tuple(str(service.uuid).lower() for service in client.services)
            self._last_characteristics = describe_characteristics(client.services)
            self._stage = "xiaomi_login"
            self._miot_link = MiotLink(client, self._login_key)
            await self._miot_link.async_open()
        except LoginRefused as err:
            self._login_refusals += 1
            if self._login_refusals >= REFUSALS_UNTIL_KEY_IS_WRONG:
                self._ask_owner_for_key()
            raise ScooterConnectionError(str(err)) from err
        except LINK_ERRORS as err:
            raise self._link_failure(err) from err
        self._login_refusals = 0
        self._session_ready = True
        self._authentication_mode = "xiaomi_account_key"
        self._control_session_started_at = datetime.now(UTC)
        self._stage = "xiaomi_session_ready"

    def _ask_owner_for_key(self) -> None:
        """Have Home Assistant ask for the current key and leave the scooter alone until then."""
        self._login_blocked = True
        self.entry.async_start_reauth(self.hass)

    def _link_failure(self, err: Exception) -> ScooterConnectionError:
        return ScooterConnectionError(
            f"Xiaomi phase '{self._stage}' failed: {type(err).__name__}: {err}")

    async def _async_read_properties(self) -> tuple[PropertyReply, ...]:
        """Read the core values together with the optional ones whose turn it is."""
        # A lost connection takes the link away from the coordinator at any moment.
        link = self._miot_link
        properties: PropertyMap = self.transport_profile.registers
        self._last_protocol = properties.protocol_label
        now = asyncio.get_running_loop().time()
        wanted = (*properties.core, *(
            spec for spec in properties.optional
            if now >= self._next_property_read_at.get(spec.address, now)))
        try:
            replies = await link.async_read(spec.address for spec in wanted)
        except LINK_ERRORS as err:
            raise self._link_failure(err) from err
        if len(replies) < len(properties.core):
            raise ScooterConnectionError("The scooter fell silent before it sent its core values")

        for spec, reply in zip(wanted, replies):
            self._next_property_read_at[spec.address] = now + _pause_after(spec, reply)
        if len(replies) < len(wanted):
            # It may be this property that silences the scooter, so try without it for a while.
            silent = wanted[len(replies)]
            self._next_property_read_at[silent.address] = now + UNKNOWN_PROPERTY_INTERVAL
        await self._async_read_module_version(link, now)
        return replies

    async def _async_read_module_version(self, link: MiotLink, now: float) -> None:
        """Read the version of the Bluetooth module now and then; it is not worth a failed session."""
        if now < self._next_module_version_read_at or link.needs_new_login:
            return
        try:
            self._module_version = await link.async_module_version()
        except LINK_ERRORS:
            _LOGGER.debug("Could not read the version of the Bluetooth module", exc_info=True)
            return
        self._next_module_version_read_at = now + STATIC_READ_INTERVAL

    def _apply_property(self, data: ScooterData, reply: PropertyReply) -> bool:
        """Store one value and note for the diagnostics what the scooter answered."""
        spec = self.transport_profile.registers.apply(data, reply)
        self._property_findings[str(reply.address)] = _finding(reply, is_used=spec is not None)
        if self._module_version:
            data.ble_version = self._module_version
        if spec is not None and spec.field == "serial":
            self._identify_serial(data.serial)
        return spec is not None

    async def _async_settle_session(self, data: ScooterData) -> None:
        """Keep the link while the readings move, else leave the scooter to other apps.

        Readings that stand still may come from a scooter that is switched off. They are
        still the last known values, but no proof that anybody saw the scooter live.
        """
        now = asyncio.get_running_loop().time()
        self._last_visit_at = datetime.now(UTC)
        if self._core_readings(data) != self._core_readings(self.data):
            self._readings_moved_at = now
            self._last_telemetry_at = self._last_visit_at

        is_at_rest = now - self._readings_moved_at >= STANDSTILL_AFTER
        link = self._miot_link
        if not is_at_rest and link is not None and not link.needs_new_login:
            return
        pause = VISIT_INTERVAL if is_at_rest else GATT_RETRY_COOLDOWN
        self._retry_not_before = max(self._retry_not_before, now + pause)
        await self._async_disconnect()
        self._stage = "scooter_at_rest" if is_at_rest else "session_used_up"

    def _core_readings(self, data: ScooterData | None) -> tuple[Any, ...] | None:
        if data is None:
            return None
        return tuple(getattr(data, spec.field) for spec in self.transport_profile.registers.core)

    def _close_miot_link(self) -> None:
        """Wake up whoever still waits for this scooter; the client is closed separately."""
        if self._miot_link is not None:
            self._miot_link.close()
            self._miot_link = None


def _pause_after(spec: PropertySpec, reply: PropertyReply) -> float:
    """Seconds until an optional property is worth another request."""
    if reply.status != PropertyStatus.OK:
        return UNKNOWN_PROPERTY_INTERVAL
    return STATIC_READ_INTERVAL if spec.static else OPTIONAL_READ_INTERVAL


def _finding(reply: PropertyReply, *, is_used: bool) -> dict[str, Any]:
    """What a bug report needs to tell whether the property map fits this scooter.

    Texts may be serial numbers, so only their length is noted.
    """
    if reply.status != PropertyStatus.OK:
        return {"status": f"0x{reply.status:04X}"}
    return {
        "type": reply.value_type.name.lower() if reply.value_type is not None else None,
        **({"length": len(reply.value)} if isinstance(reply.value, str) else {"value": reply.value}),
        "used": is_used,
    }
