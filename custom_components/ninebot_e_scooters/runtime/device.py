"""Model identity, capability gates, telemetry freshness and diagnostics."""

from __future__ import annotations
import asyncio
from datetime import datetime
from typing import Any
from homeassistant.components import persistent_notification
from homeassistant.helpers import device_registry
from ..helpers.notices import notice_text
from ..helpers.utilities import UTC
from ..const import CONF_MODEL, DOMAIN, MANUFACTURER
from ..models.profiles import (
    AUTO_MODEL,
    M365_LEGACY,
    M365_PRO_CRYPTO,
    XIAOMI_1S_WRITABLE_SETTINGS,
    SEGWAY_NINEBOT,
    effective_profile,
    identify_generation,
    identify_model,
    needs_login_key,
    supports_write,
    uses_ninebot_word_registers,
)
from ..models.transports import CLASSIC_HANDSHAKE, transport_for_family
from ..protocols.data import ScooterData
from ..protocols.ninebot.packet import DeviceId
from .constants import TELEMETRY_CACHE_SECONDS, VISIT_INTERVAL, VISIT_TOLERANCE
import logging

_LOGGER = logging.getLogger(__name__)


class DeviceMixin:
    """Device operations on the coordinator session."""

    def _show_transport_notice(self) -> None:
        """Explain why a pairing prompt cannot appear until 0x5B is received."""
        now = asyncio.get_running_loop().time()
        if self._last_transport_notice_at and now - self._last_transport_notice_at < 120:
            return
        self._last_transport_notice_at = now
        phase = self._stage
        detail = notice_text(
            self.hass, "connection_init" if phase == "ble129_init_5b" else "connection_link")
        legacy = (getattr(self, "_legacy_link", None) is not None
                  or getattr(self, "model", None) == "Mi Electric Scooter")
        if getattr(self, "needs_login_key", False):
            advice = "connection_key_login"
        else:
            advice = "connection_legacy" if legacy else "connection_button"
        persistent_notification.async_create(
            self.hass,
            f"{detail}\n\n{notice_text(self.hass, advice)}"
            + notice_text(self.hass, "connection_footer", phase=phase),
            title=notice_text(self.hass, "connection_title"),
            notification_id=f"ninebot_e_scooters_connection_{self.entry.entry_id}",
        )

    def _identify_serial(self, serial: str | bytes) -> None:
        """Record model evidence without replacing the selected connection profile."""
        finding = identify_model(serial, self.device_name)
        previous = self._model_identification
        if finding.model and previous.model and finding.model != previous.model and not self._model_conflict:
            self._model_conflict = True
            _LOGGER.warning("Scooter dashboard and controller serials indicate different models; writes disabled")
        if finding.model or (finding.serial_prefix and not previous.model):
            self._model_identification = finding

    def _identify_handshake_board(self, answering_board: int) -> None:
        """Let the answering Bluetooth module name the generation of an unidentified scooter.

        A serial that names a model outranks this: it is the more specific evidence.
        """
        finding = identify_generation(answering_board)
        if finding is not None and self._model_identification.model is None:
            self._model_identification = finding

    @property
    def _handshake_boards(self) -> tuple[DeviceId, ...]:
        """Bluetooth modules to ask for the 0x5B challenge, in order."""
        transport = self.transport_profile
        if transport is not None:
            return transport.handshake_boards
        # No profile yet: a Ninebot may belong to either board numbering,
        # anything else is treated as the Xiaomi it has always been.
        if self._model_identification.brand == SEGWAY_NINEBOT:
            return CLASSIC_HANDSHAKE
        return (DeviceId.DASHBOARD,)

    @property
    def app_key_hex(self) -> str | None:
        """The session password in use, as it is stored in the config entry."""
        return self._app_key.hex() if self._app_key is not None else None

    @property
    def login_key_hex(self) -> str | None:
        """The key of the scooter's owner, as it is stored in the config entry."""
        return self._login_key.hex() if self._login_key is not None else None

    @property
    def lacks_login_key(self) -> bool:
        """Whether the scooter only answers its owner and nobody has provided the key yet."""
        return self.needs_login_key and self._login_key is None

    @property
    def waits_for_login_key(self) -> bool:
        """Whether the scooter is left alone until its owner has provided another key."""
        return self._login_blocked

    @property
    def detected_model(self) -> str | None:
        """Return a model only when the serial prefix is documented and consistent."""
        return None if self._model_conflict else self._model_identification.model

    @property
    def display_model(self) -> str:
        """Expose a detected model without changing the user's saved selection."""
        return self.detected_model or ("Xiaomi Scooter (BLE129)" if self.model == AUTO_MODEL else self.model)

    @property
    def has_hardware_tested_profile(self) -> bool:
        """Whether the effective model profile was verified on real hardware."""
        profile = effective_profile(self.model, self._model_identification)
        return bool(profile and profile.hardware_tested)

    def supports_action(self, field: str) -> bool:
        """Gate every write by a vetted profile and any conflicting evidence."""
        if self._model_conflict:
            return False
        if (registers := getattr(self.transport_profile, "registers", None)) is not None:
            return field in registers.writable_fields
        return supports_write(self.model, self._model_identification, field)

    def _uses_legacy_m365(self) -> bool:
        """Select the four-dot 55 AA adapter only for an identified/selected M365."""
        profile = effective_profile(self.model, self._model_identification)
        return profile is not None and profile.protocol == M365_LEGACY

    def _uses_m365_pro_crypto(self) -> bool:
        """Select read-only BLE110/122 probes without enabling 1S writes."""
        profile = effective_profile(self.model, self._model_identification)
        return profile is not None and profile.protocol == M365_PRO_CRYPTO

    def _uses_ninebot(self) -> bool:
        """Keep Ninebot word-register reads separate from Xiaomi block reads."""
        return uses_ninebot_word_registers(effective_profile(self.model, self._model_identification))

    @property
    def needs_login_key(self) -> bool:
        """Whether the scooter only lets in a host that has the key of its owner."""
        return needs_login_key(effective_profile(self.model, self._model_identification))

    @property
    def transport_profile(self):
        """Expose the selected family's transport boundary for future adapters."""
        profile = effective_profile(self.model, self._model_identification)
        return transport_for_family(profile.protocol) if profile is not None else None

    @property
    def provided_fields(self) -> frozenset[str] | None:
        """Fields the selected register map can fill; None when it is not known in advance."""
        registers = getattr(self.transport_profile, "registers", None)
        return None if registers is None else registers.provided_fields

    def _sync_device_registry(self, data: ScooterData) -> None:
        """Keep model and firmware version on the device page current; both can change later."""
        if getattr(self, "_auto_model_pending", False) and self.detected_model:
            self.model = self.detected_model
            self._auto_model_pending = False
            self.hass.config_entries.async_update_entry(
                self.entry,
                options={**self.entry.options, CONF_MODEL: self.model},
            )
        details = (self.display_model, data.firmware_version)
        if self._registered_details == details:
            return
        try:
            registry = device_registry.async_get(self.hass)
            device = next((
                device for device in device_registry.async_entries_for_config_entry(registry, self.entry.entry_id)
                if (DOMAIN, self.address) in device.identifiers
            ), None)
            if device is None:
                return
            registry.async_update_device(
                device.id,
                model=self.display_model,
                manufacturer=self._model_identification.brand or MANUFACTURER,
                sw_version=data.firmware_version or device.sw_version,
            )
            self._registered_details = details
        except Exception:
            # Device metadata is optional; never interrupt validated telemetry.
            _LOGGER.debug("Could not update scooter model in HA device registry", exc_info=True)

    @property
    def telemetry_cache_valid(self) -> bool:
        """Whether actual decoded telemetry may be shown as a last-known value.

        A GATT/handshake failure does not erase data, but a value older than
        ten minutes must no longer be presented as a current sensor reading.
        """
        last = self._last_telemetry_at
        return last is not None and (
            0 <= (datetime.now(UTC) - last).total_seconds() <= TELEMETRY_CACHE_SECONDS
        )

    @property
    def scooter_reachable(self) -> bool:
        """Whether a session is open, or was only left until the next visit.

        A scooter at rest that asks for its owner's key gets a visit every few minutes.
        In between it still counts as reachable, unless it was lost during the last one.
        """
        client = self._client
        if self._session_ready and client is not None and client.is_connected:
            return True
        visited = self._last_visit_at
        return visited is not None and (
            0 <= (datetime.now(UTC) - visited).total_seconds() <= VISIT_INTERVAL + VISIT_TOLERANCE
        )

    @property
    def telemetry_stale(self) -> bool:
        """True unless a completed telemetry read and BLE session are current.

        In standby a scooter keeps its session but answers no read, so the age
        of the last answer counts as well.
        """
        return (
            not self.telemetry_cache_valid
            or not self.last_update_success
            or not self.scooter_reachable
        )

    def setting_fresh(self, field: str) -> bool:
        """Show a confirmed setting from the current authenticated BLE session."""
        read_at = self._setting_read_at.get(field)
        return (
            not self._shutting_down
            and self._session_ready
            and self._client is not None
            and self._client.is_connected
            and read_at is not None
            and self._control_session_started_at is not None
            and read_at >= self._control_session_started_at
            and (datetime.now(UTC) - read_at).total_seconds() <= max(90, 3 * self.poll_interval)
        )

    def _remember_failed_session(self, error_type: str) -> None:
        """Keep non-secret failure metadata after the transport is reset."""
        self._last_failure_snapshot = {
            "at": datetime.now(UTC).isoformat(),
            "phase": self._stage,
            "error_type": error_type,
            "message_counter": self._crypto.message_counter if self._crypto else None,
            "last_decoded_reply": self._last_reply_command,
            "notification_count": self._raw_notification_count,
            "notification_callback_errors": getattr(self, "_notification_callback_errors", 0),
            "rejected_crypto_frames": self._rejected_crypto_frames,
            "last_rejected_frame_counter16": self._last_rejected_frame_counter16,
            "last_frame_issue": self._last_frame_issue,
            "gatt_failure": self._gatt_last_failure,
        }

    @property
    def diagnostics(self) -> dict[str, Any]:
        """Return diagnostics information."""
        return {
            "hardware_tested_profile": self.has_hardware_tested_profile,
            "consecutive_failed_sessions": self._backoff.failures,
            "retry_cooldown_remaining_s": round(max(0, self._retry_not_before - asyncio.get_running_loop().time()), 1),
            "address": self.address,
            "device_name": self.device_name,
            "configured_model": self.model,
            "detected_model": self.detected_model,
            "model_evidence": self._model_identification.evidence,
            "model_serial_prefix": self._model_identification.serial_prefix,
            "model_conflict": self._model_conflict,
            "model_brand": self._model_identification.brand,
            "model_protocol": (profile.protocol if (profile := effective_profile(self.model, self._model_identification)) else None),
            "transport_adapter_implemented": (transport.adapter_implemented if (transport := self.transport_profile) else False),
            "documented_ble_versions": list(transport.documented_ble_versions) if transport else [],
            "writable_settings": sorted(field for field in XIAOMI_1S_WRITABLE_SETTINGS if self.supports_action(field)),
            "poll_interval": self.poll_interval,
            "connection_strategy": "ha_recent_advertisement_direct_bledevice_with_bluez_backoff",
            "gatt_attempts": self._gatt_attempts,
            "gatt_successes": self._gatt_successes,
            "gatt_last_duration_s": self._gatt_last_duration_s,
            "gatt_last_failure": self._gatt_last_failure,
            "last_seen_scanner_source": self._last_seen_scanner_source,
            "connected_scanner_source": self._connected_scanner_source,
            "last_unexpected_session_duration_s": self._last_unexpected_session_duration_s,
            "scanner_short_disconnects": dict(self._scanner_short_disconnects),
            "scanner_retry_cooldown_remaining_s": {
                source: round(max(0, until - asyncio.get_running_loop().time()), 1)
                for source, until in self._scanner_avoid_until.items()
            },
            "last_failure_snapshot": self._last_failure_snapshot,
            "last_seen_rssi": self._last_seen_rssi,
            "last_ble_address_type": getattr(self, "_last_ble_address_type", None),
            "crypto_name_source": self._crypto_name_source,
            "crypto_name_matches_saved": self._crypto_name_matches_saved,
            "last_write_mode": self._last_write_mode,
            "last_lock_status_word": self._last_lock_status_word,
            "last_b0_lock_byte": self._last_b0_lock_byte,
            "last_bluez_path": getattr(self, "_last_bluez_path", None),
            "pairing_completed": self._pairing_completed,
            "pairing_failed": self._pairing_failed,
            "session_ready": self._session_ready,
            "message_counter": self._crypto.message_counter if self._crypto else None,
            "last_update_success": self.last_update_success,
            "last_telemetry_at": self._last_telemetry_at.isoformat() if self._last_telemetry_at else None,
            "last_speed_at": self._last_speed_at.isoformat() if self._last_speed_at else None,
            "authentication_mode": self._authentication_mode,
            "consecutive_empty_reads": self._empty_read_count,
            "setting_read_at": {key: value.isoformat() for key, value in self._setting_read_at.items()},
            "control_ready": self.control_ready,
            "setting_available": {
                field: self.setting_fresh(field)
                for field in sorted(XIAOMI_1S_WRITABLE_SETTINGS)
            },
            "telemetry_cache_valid": self.telemetry_cache_valid,
            "telemetry_stale": self.telemetry_stale,
            "last_error": self._last_error,
            "stage": self._stage,
            "last_reply_command": self._last_reply_command,
            "last_protocol": self._last_protocol,
            "services": list(self._last_services),
            "characteristics": list(self._last_characteristics),
            "handshake_board": f"0x{self._handshake_board:02X}",
            "scooter_has_session_password": self._scooter_has_session_password,
            "raw_notification_count": self._raw_notification_count,
            "notification_callback_errors": self._notification_callback_errors,
            "rejected_crypto_frames": self._rejected_crypto_frames,
            "last_frame_issue": self._last_frame_issue,
            "rx_buffer_length": len(self._rx_buffer),
            "unexpected_disconnect_count": self._disconnect_count,
            "disconnect_cleanup_count": self._disconnect_cleanup_count,
            "recovery_scan_count": self._recovery_scan_count,
            "existing_key_retries": self._existing_key_retries,
            "login_refusals": self._login_refusals,
            "waits_for_login_key": self.waits_for_login_key,
            "properties": dict(self._property_findings),
            "optional_registers": dict(self._extra_supported),
            "unanswered_registers": sorted(self._unanswered_until),
            "optional_payload_lengths": dict(self._extra_payload_lengths),
            "data": self.data.as_dict() if self.data else {},
        }
