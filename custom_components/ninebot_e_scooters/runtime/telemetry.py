"""Model-specific polling, decoded telemetry and last-known-value storage."""

from __future__ import annotations
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import datetime
from typing import Any
from homeassistant.components import persistent_notification
from homeassistant.core import CoreState
from homeassistant.helpers.update_coordinator import UpdateFailed
from ..helpers.utilities import UTC
from ..const import MODEL
from ..protocols.ninebot.packet import (
    CMD_READ,
    CMD_READ_ACK,
    TARGET_ESC,
    DeviceId,
    NinebotPacket,
    RegisterReadSize,
    Xiaomi1sBmsRegister,
    Xiaomi1sEscRegister,
    Xiaomi1sFastTelemetry,
    XIAOMI1S_CONTROLLER_REPLY_IDS,
    XIAOMI1S_KNOWN_LOCK_BYTES,
    make_read,
)
from ..protocols.xiaomi import ScooterData, ScooterMessage, apply_message
from ..protocols.ninebot.registers import ESC_STATUS
from ..protocols.ninebot.registers import apply_packet as apply_ninebot_packet
from ..helpers.link_security import clear_link_security_issue
from ..helpers.storage import restore, snapshot
from .errors import ScooterConnectionError
from .constants import (
    EXTRA_READ_REGISTERS,
    GATT_RETRY_COOLDOWN,
    KNOWN_STATIC_READ_DELAY,
    M365_OPTIONAL_READS,
    M365_PRO_OPTIONAL_READS,
    ONCE_PER_SESSION,
    STANDBY_POLL_INTERVAL,
    STATIC_EXTRA_NAMES,
    TELEMETRY_SAVE_DELAY,
    OptionalRead,
)
import logging

_LOGGER = logging.getLogger(__name__)


class TelemetryMixin:
    """Telemetry operations on the coordinator session."""

    async def async_restore_saved_data(self) -> None:
        """Restore verified readings without treating them as a live BLE session."""
        try:
            await self._feedback_invitation.async_load()
            payload = await self._telemetry_store.async_load()
            data, last_read_at = restore(payload, self.address)
        except (OSError, ValueError, TypeError):
            _LOGGER.debug("Could not restore scooter telemetry", exc_info=True)
            return
        if data is None:
            return
        self._last_telemetry_at = last_read_at
        if data.serial:
            self._identify_serial(data.serial)
        self.async_set_updated_data(data)

    async def _async_update_data(self) -> ScooterData:
        """Fetch telemetry only after HA startup and when BLE can see the scooter."""
        # CoordinatorEntity may schedule an interval refresh while HA is still
        # starting. Do not involve the Bluetooth stack in that phase: the
        # adapter and scooter discovery history may not exist yet.
        if self.hass.state is not CoreState.running:
            self._stage = "waiting_for_home_assistant"
            return self.data or ScooterData()

        # Do not burn connection slots on cached BLEDevice objects from 58-118
        # seconds ago. Each attempt requires an unconsumed live advertisement.
        now = asyncio.get_running_loop().time()
        connected_session = (
            self._session_ready and self._client is not None and self._client.is_connected
        )
        if not connected_session and (
            self._pending_ble_device is None or now - self._pending_seen_at > 5.0
        ):
            self._pending_ble_device = None
            self._stage = "waiting_for_live_advertisement"
            return self.data or ScooterData()

        if now < self._retry_not_before:
            self._stage = "waiting_for_connect_cooldown"
            return self.data or ScooterData()
        try:
            async with self._command_lock:
                await self._async_ensure_session()
                replies = await self._async_read_registers()
                if self._client is None or not self._client.is_connected or not self._session_ready:
                    raise ScooterConnectionError("Scooter disconnected during telemetry refresh")
        except ScooterConnectionError as err:
            self._last_error = str(err)
            self._remember_failed_session(type(err).__name__)
            self._transport_failures += 1
            if (not self._pairing_completed or self._stage == "ble129_init_5b"
                    or self._transport_failures >= 3):
                self._show_transport_notice()
            # A short GATT retry set by _async_ensure_session() was previously
            # overwritten here with 15 seconds. Preserve the phase-specific
            # cooldown while keeping handshake failures less aggressive.
            cooldown = (
                self._gatt_retry_cooldown
                if self._stage in ("gatt_connect", "gatt_disconnected")
                else 15.0
            )
            if (backoff := getattr(self, "_backoff", None)) is not None:
                cooldown = backoff.failed(
                    cooldown,
                    needs_confirmation="pairing" in self._stage or "confirmation" in self._stage,
                )
            self._retry_not_before = max(
                self._retry_not_before,
                asyncio.get_running_loop().time() + cooldown,
            )
            await self._async_disconnect()
            raise UpdateFailed(str(err)) from err
        except Exception as err:
            self._last_error = str(err)
            self._remember_failed_session(type(err).__name__)
            cooldown = 15.0
            if (backoff := getattr(self, "_backoff", None)) is not None:
                cooldown = backoff.failed(cooldown)
            self._retry_not_before = max(self._retry_not_before, asyncio.get_running_loop().time() + cooldown)
            _LOGGER.exception("Unexpected Xiaomi Scooter communication error")
            await self._async_disconnect()
            raise UpdateFailed(
                f"{self._stage}: {type(err).__name__}: {err!r}"
            ) from err

        if not replies and getattr(self.transport_profile, "esc_sleeps_in_standby", False):
            self._stage = "scooter_standby"
            self._retry_not_before = max(
                self._retry_not_before, asyncio.get_running_loop().time() + STANDBY_POLL_INTERVAL)
            _LOGGER.debug("Scooter ESC silent; keeping the link while it is in standby")
            return self.data or ScooterData()

        if not replies:
            self._empty_read_count += 1
            self._last_error = "No telemetry reply in the authenticated session"
            if self._empty_read_count >= 2:
                self._remember_failed_session("NoTelemetryReplies")
                cooldown = GATT_RETRY_COOLDOWN
                if (backoff := getattr(self, "_backoff", None)) is not None:
                    cooldown = backoff.failed(cooldown)
                self._retry_not_before = max(self._retry_not_before, asyncio.get_running_loop().time() + cooldown)
                await self._async_disconnect()
            raise UpdateFailed("Scooter connected but returned no telemetry")

        self._empty_read_count = 0
        data = replace(self.data) if self.data is not None else ScooterData()
        decoded_count = 0
        registers = getattr(self.transport_profile, "registers", None)
        reads_properties = getattr(self, "needs_login_key", False)
        for packet in replies:
            if reads_properties:
                decoded_count += self._apply_property(data, packet)
                continue
            if getattr(self, "_uses_ninebot", lambda: False)():
                if apply_ninebot_packet(data, packet, registers):
                    decoded_count += 1
                    if ((packet.source, packet.index) == (ESC_STATUS.target, ESC_STATUS.index)
                            and data.is_lock_on is not None):
                        self._setting_read_at["is_lock_on"] = datetime.now(UTC)
                    if packet.index == 0x10 and data.serial:
                        self._identify_serial(data.serial)
                continue
            if (
                packet.source in XIAOMI1S_CONTROLLER_REPLY_IDS
                and packet.index == Xiaomi1sEscRegister.FAST_TELEMETRY
                and len(packet.data) > Xiaomi1sFastTelemetry.LOCK_BYTE_OFFSET
            ):
                self._last_b0_lock_byte = packet.data[Xiaomi1sFastTelemetry.LOCK_BYTE_OFFSET]
            if self.display_model == MODEL and packet.index == Xiaomi1sEscRegister.LOCK_STATUS:
                # On this 1S, B2 is an ESC status word. It has not been
                # proven to represent the lock; retain it for diagnostics.
                if packet.source in XIAOMI1S_CONTROLLER_REPLY_IDS and len(packet.data) >= RegisterReadSize.WORD:
                    self._last_lock_status_word = int.from_bytes(packet.data[:2], "little")
                continue
            if apply_message(
                data,
                ScooterMessage(
                    direction=packet.source,
                    read_write=packet.command,
                    attribute=packet.index,
                    payload=packet.data,
                ),
            ):
                decoded_count += 1
                if (packet.source in XIAOMI1S_CONTROLLER_REPLY_IDS
                        and packet.index == Xiaomi1sEscRegister.GENERAL_INFO and data.serial):
                    self._identify_serial(data.serial)
                if (packet.source in XIAOMI1S_CONTROLLER_REPLY_IDS
                        and packet.index in (Xiaomi1sEscRegister.FAST_TELEMETRY,
                                             Xiaomi1sEscRegister.QUICK_SPEED)):
                    self._last_speed_at = datetime.now(UTC)
                if packet.source in XIAOMI1S_CONTROLLER_REPLY_IDS:
                    fields = {
                        Xiaomi1sEscRegister.FAST_TELEMETRY: ("is_lock_on",),
                        Xiaomi1sEscRegister.WORK_MODE: ("work_mode",),
                        Xiaomi1sEscRegister.SUPPLEMENTARY_KERS: ("kers_mode", "is_cruise_on", "is_tail_light_on"),
                        Xiaomi1sEscRegister.CRUISE: ("is_cruise_on",),
                        Xiaomi1sEscRegister.TAIL_LIGHT: ("is_tail_light_on",),
                        Xiaomi1sEscRegister.LOCK_STATUS: ("is_lock_on",),
                    }.get(packet.index, ())
                    for field in fields:
                        if (packet.index == Xiaomi1sEscRegister.FAST_TELEMETRY
                                and field == "is_lock_on"
                                and packet.data[Xiaomi1sFastTelemetry.LOCK_BYTE_OFFSET]
                                not in XIAOMI1S_KNOWN_LOCK_BYTES):
                            continue
                        if packet.index == Xiaomi1sEscRegister.SUPPLEMENTARY_KERS and len(packet.data) < {
                            "kers_mode": 2, "is_cruise_on": 4, "is_tail_light_on": 6,
                        }[field]:
                            continue
                        if getattr(data, field) is not None:
                            self._setting_read_at[field] = datetime.now(UTC)
                _LOGGER.debug(
                    "Scooter telemetry decoded: register=0x%02X payload_len=%d",
                    packet.index, len(packet.data),
                )
            else:
                if (packet.source in XIAOMI1S_CONTROLLER_REPLY_IDS
                        and packet.index == Xiaomi1sEscRegister.LOCK_STATUS
                        and len(packet.data) >= RegisterReadSize.WORD):
                    self._last_lock_status_word = int.from_bytes(packet.data[:2], "little")
                is_expected = (packet.index in (Xiaomi1sEscRegister.LOCK_STATUS,
                                                Xiaomi1sBmsRegister.VERSION_STANDARD)
                               and len(packet.data) == RegisterReadSize.WORD)
                is_reported = (packet.source, packet.index) in self._reported_layouts
                self._reported_layouts.add((packet.source, packet.index))
                log_unsupported = _LOGGER.debug if is_expected or is_reported else _LOGGER.warning
                log_unsupported(
                    "Scooter telemetry register 0x%02X replied with %d bytes, "
                    "but its payload layout is not yet supported",
                    packet.index, len(packet.data),
                )

        if reads_properties:
            await self._async_settle_session(data)
        if decoded_count == 0:
            raise UpdateFailed(
                "Scooter replied to telemetry requests but none of the "
                "payload layouts could be decoded; see register lengths in debug log"
            )

        self._last_error = None
        self._transport_failures = 0
        if (backoff := getattr(self, "_backoff", None)) is not None:
            backoff.reset()
        persistent_notification.async_dismiss(
            self.hass, f"ninebot_e_scooters_connection_{self.entry.entry_id}"
        )
        if not reads_properties:
            self._last_telemetry_at = datetime.now(UTC)
        self._feedback_invitation.note_live_reading(self.display_model, self.has_hardware_tested_profile)
        if getattr(self.transport_profile, "refuses_link_security", False):
            clear_link_security_issue(self.hass, self.entry.entry_id)
        self._sync_device_registry(data)
        self._save_readings_later()
        return data

    def _save_readings_later(self) -> None:
        """Have the newest readings written within the save delay.

        One request covers all polls until then; repeating it would only push the
        write back. Home Assistant also writes what is pending when it stops.
        """
        if not self._save_pending:
            self._save_pending = True
            self._telemetry_store.async_delay_save(self._readings_to_save, TELEMETRY_SAVE_DELAY)

    def _readings_to_save(self) -> dict[str, Any]:
        """Collect the readings at the moment they are written."""
        self._save_pending = False
        return snapshot(self.address, self.data, self._last_telemetry_at)

    @staticmethod
    def _legacy_as_packet(message: ScooterMessage) -> NinebotPacket:
        """Use the shared decoded-data path after validating a 55 AA frame."""
        return NinebotPacket(
            message.direction, DeviceId.PHONE, message.read_write,
            message.attribute, message.payload,
        )

    def _is_known(self, field: str) -> bool:
        """Whether the scooter ever told this value, maybe in an earlier session."""
        return getattr(self.data, field, None) is not None

    async def _async_read_next_optional(
        self, reads: tuple[OptionalRead, ...],
        send: Callable[[DeviceId, int, int], Awaitable[NinebotPacket | None]],
    ) -> tuple[NinebotPacket, ...]:
        """Read the register that has been due for the longest time, if there is any."""
        now = asyncio.get_running_loop().time()
        due_at = self._next_setting_read_at
        settled = {read.name for read in reads if read.static and self._is_known(read.field)}
        for read in reads:
            due_at.setdefault(read.name, now + KNOWN_STATIC_READ_DELAY if read.name in settled else now)
        read = min(reads, key=lambda read: due_at[read.name])
        if now < due_at[read.name]:
            return ()
        due_at[read.name] = now + read.pause
        reply = await send(read.target, read.register, read.length)
        if reply is None:
            return ()
        if read.name in settled:
            due_at[read.name] = ONCE_PER_SESSION
        return (reply,)

    async def _async_read_legacy_registers(self) -> list[NinebotPacket]:
        """Read the core values of an M365 and one optional register."""
        assert self._legacy_link is not None
        replies: list[NinebotPacket] = []
        if self._initial_telemetry is not None:
            replies.append(self._initial_telemetry)
            self._initial_telemetry = None
        else:
            speed = await self._legacy_link.read(
                DeviceId.ESC, Xiaomi1sEscRegister.FAST_TELEMETRY,
                RegisterReadSize.FAST_TELEMETRY,
            )
            if speed is not None:
                replies.append(self._legacy_as_packet(speed))
        battery = await self._legacy_link.read(
            DeviceId.BMS, Xiaomi1sBmsRegister.BATTERY_INFO,
            RegisterReadSize.TRIP_AND_BATTERY,
        )
        if battery is not None:
            replies.append(self._legacy_as_packet(battery))
        if not replies:
            return replies

        async def send(target: DeviceId, register: int, length: int) -> NinebotPacket | None:
            message = await self._legacy_link.read(target, register, length, timeout=1.4)
            return None if message is None else self._legacy_as_packet(message)

        replies.extend(await self._async_read_next_optional(M365_OPTIONAL_READS, send))
        return replies

    async def _async_read_registers(self) -> list[NinebotPacket]:
        """Read the core telemetry registers."""
        if getattr(self, "_legacy_link", None) is not None:
            return await self._async_read_legacy_registers()
        if getattr(self, "needs_login_key", False):
            return await self._async_read_properties()
        if getattr(self, "_uses_ninebot", lambda: False)():
            return await self._async_read_ninebot_registers()
        m365_pro = getattr(self, "_uses_m365_pro_crypto", lambda: False)()
        if m365_pro:
            self._last_protocol = "M365 Pro BLE110/122 (5A A5)"
        requests = (
            make_read(DeviceId.ESC, Xiaomi1sEscRegister.FAST_TELEMETRY, RegisterReadSize.FAST_TELEMETRY),
            make_read(DeviceId.ESC, Xiaomi1sEscRegister.TRIP_INFO, RegisterReadSize.TRIP_AND_BATTERY),
            # The firmware's range estimate is intentionally hidden and does
            # not need to consume a BLE request on every telemetry refresh.
            make_read(DeviceId.BMS, Xiaomi1sBmsRegister.BATTERY_INFO, RegisterReadSize.TRIP_AND_BATTERY),
        )
        if m365_pro:
            # BLE110/122 share the encrypted framing, but the 1S's fast
            # settings and extra register sweep are firmware specific.
            requests = tuple(request for request in requests
                             if request.index != Xiaomi1sEscRegister.TRIP_INFO)
        replies: list[NinebotPacket] = []
        if self._initial_telemetry is not None:
            replies.append(self._initial_telemetry)
            self._initial_telemetry = None
        for request in requests:
            if request.index == Xiaomi1sEscRegister.FAST_TELEMETRY and replies:
                continue
            response = await self._async_crypto_request(
                request,
                # Xiaomi answers read requests with 0x01. 0x04 is the
                # Ninebot-family read ACK; accept both, then check register,
                # sender and recipient before using the data.
                expected_commands={CMD_READ, CMD_READ_ACK},
                timeout=2.0,
                accept_timeout=True,
                # A single unanswered register is tolerated; a complete
                # telemetry failure still raises UpdateFailed below.
                quiet_timeout=True,
            )
            if response is None:
                continue

            # Source, target and register are already validated inside
            # _async_crypto_request(). In 5A A5, the native sources are 0x20
            # (controller) and 0x22 (BMS); the older 55 AA aliases 0x23/0x25
            # are accepted there for firmware compatibility.
            replies.append(response)

        if not replies:
            return replies

        if m365_pro:
            async def send(target: DeviceId, register: int, length: int) -> NinebotPacket | None:
                return await self._async_crypto_request(
                    make_read(target, register, length),
                    expected_commands={CMD_READ, CMD_READ_ACK},
                    timeout=1.25, accept_timeout=True, quiet_timeout=True,
                )

            replies.extend(await self._async_read_next_optional(M365_PRO_OPTIONAL_READS, send))
            return replies

        # Refresh mode each cycle and one other setting per cycle so mode
        # cannot starve the KERS, cruise, light, or lock state reads.
        now = asyncio.get_running_loop().time()
        if now >= self._next_setting_read_at.get("ride_mode", 0):
            self._next_setting_read_at["ride_mode"] = now + max(8, getattr(self, "poll_interval", 10))
            mode_response = await self._async_crypto_request(
                make_read(TARGET_ESC, Xiaomi1sEscRegister.WORK_MODE, RegisterReadSize.WORD),
                expected_commands={CMD_READ, CMD_READ_ACK},
                timeout=1.0, accept_timeout=True, quiet_timeout=True,
            )
            if mode_response is not None:
                replies.append(mode_response)
            else:
                self._next_setting_read_at["ride_mode"] = now + 10
        for key, register, length in (
            ("supplementary", Xiaomi1sEscRegister.SUPPLEMENTARY_KERS, RegisterReadSize.SUPPLEMENTARY),
            ("cruise", Xiaomi1sEscRegister.CRUISE, RegisterReadSize.WORD),
            ("tail_light", Xiaomi1sEscRegister.TAIL_LIGHT, RegisterReadSize.WORD),
        ):
            if key in ("cruise", "tail_light") and self.data is not None:
                field = "is_cruise_on" if key == "cruise" else "is_tail_light_on"
                read_at = self._setting_read_at.get(field)
                if read_at is not None and (datetime.now(UTC) - read_at).total_seconds() < 45:
                    continue
            if now < self._next_setting_read_at.get(key, 0):
                continue
            self._next_setting_read_at[key] = now + 30
            response = await self._async_crypto_request(
                make_read(TARGET_ESC, register, length),
                expected_commands={CMD_READ, CMD_READ_ACK},
                timeout=1.0, accept_timeout=True, quiet_timeout=True,
            )
            if response is not None:
                replies.append(response)
            else:
                self._next_setting_read_at[key] = now + 10
            break

        # One optional register per poll, and only after the core readings: it must not
        # delay the battery or the odometer, nor flood a firmware that does not know it.
        extra = None
        for _ in EXTRA_READ_REGISTERS:
            candidate = EXTRA_READ_REGISTERS[self._extra_index % len(EXTRA_READ_REGISTERS)]
            self._extra_index += 1
            if now >= self._next_setting_read_at.get(candidate[0], 0):
                extra = candidate
                break
        if (self.data is not None and self.data.battery_health_percent is None
                and self._extra_index >= 3
                and now >= self._next_setting_read_at.get("battery_health_retry", 0)
                and extra is not None and extra[0] != "bms_battery_health"):
            # A missing health value should be retried promptly, while other
            # optional reads still get their turn between these attempts.
            self._next_setting_read_at["battery_health_retry"] = now + 60
            extra = next(item for item in EXTRA_READ_REGISTERS if item[0] == "bms_battery_health")
        if (self.data is not None and self.data.battery_manufacture_date is None
                and self._extra_index >= len(EXTRA_READ_REGISTERS)
                and now >= self._next_setting_read_at.get("battery_date_retry", 0)
                and extra is not None and extra[0] != "bms_manufacture_date"):
            # Retry a missing static BMS date without repeating every other
            # static register or starving dynamic telemetry.
            self._next_setting_read_at["battery_date_retry"] = now + 120
            extra = next((item for item in EXTRA_READ_REGISTERS
                          if item[0] == "bms_manufacture_date"), extra)
        if extra is not None:
            if extra[0] == "bms_manufacture_date":
                self._next_setting_read_at["battery_date_retry"] = now + 120
            name, target, register, length = extra
            if name in STATIC_EXTRA_NAMES:
                self._next_setting_read_at[name] = ONCE_PER_SESSION
            self._stage = f"optional_read_0x{register:02X}"
            try:
                extra_response = await self._async_crypto_request(
                    make_read(target, register, length),
                    expected_commands={CMD_READ, CMD_READ_ACK},
                    timeout=1.25,
                    accept_timeout=True,
                    quiet_timeout=True,
                )
                self._extra_supported[name] = extra_response is not None
                if extra_response is not None:
                    self._extra_payload_lengths[name] = len(extra_response.data)
                    replies.append(extra_response)
            except ScooterConnectionError as err:
                # A truly broken link will still be noticed on the next core
                # refresh; do not throw away this cycle's good core values.
                _LOGGER.debug("Optional scooter register %s failed: %s", name, err)
                self._extra_supported[name] = False
            finally:
                # A disconnect during an optional read must keep its actual
                # phase so the GATT retry gets a short transport cooldown.
                if self._stage != "gatt_disconnected":
                    self._stage = "ble129_session_ready"

        return replies
