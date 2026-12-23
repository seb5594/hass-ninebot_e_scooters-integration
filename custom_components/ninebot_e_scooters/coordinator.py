"""Home Assistant coordinator for Ninebot and Xiaomi scooter sessions."""

from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timedelta
import secrets
from typing import Any
from bleak import BleakClient
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from .const import CONF_LOGIN_KEY, CONF_MODEL, DEFAULT_POLL_INTERVAL, MODEL
from .helpers.feedback import FeedbackInvitation
from .protocols.legacy import LegacyM365Link
from .protocols.miot.frames import PropertyId
from .protocols.miot.link import MiotLink
from .protocols.ninebot.crypto import NinebotCrypto
from .protocols.ninebot.packet import DeviceId, NinebotPacket
from .models.profiles import AUTO_MODEL, configured_model, identify_model
from .helpers.sensor_groups import selected_sensor_groups
from .protocols.xiaomi import ScooterData
from .helpers.storage import storage_key
from .runtime.constants import GATT_RETRY_COOLDOWN
from .runtime.device import DeviceMixin
from .runtime.connection import ConnectionMixin
from .runtime.session import SessionMixin
from .runtime.requests import RequestsMixin
from .runtime.telemetry import TelemetryMixin
from .runtime.controls import ControlsMixin
from .runtime.miot import MiotMixin
from .runtime.ninebot import BoardWatch, NinebotMixin
from .helpers.utilities import ConnectionBackoff, parse_app_key, parse_login_key
from .runtime.errors import ScooterConnectionError as ScooterConnectionError

_LOGGER = logging.getLogger(__name__)


class ScooterCoordinator(DeviceMixin, ConnectionMixin, SessionMixin, RequestsMixin, TelemetryMixin, ControlsMixin, NinebotMixin, MiotMixin, DataUpdateCoordinator[ScooterData]):
    """Own one scooter session and expose it to Home Assistant entities."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, address: str, name: str, poll_interval: int = DEFAULT_POLL_INTERVAL) -> None:
        """Initialize the coordinator."""
        self.address = address
        self.device_name = name
        self.model = configured_model(entry.options.get(CONF_MODEL, MODEL))
        self._auto_model_pending = self.model == AUTO_MODEL
        self._model_identification = identify_model(None, name)
        self._model_conflict = False
        # Model and firmware version as the device page shows them.
        self._registered_details: tuple[str, str | None] | None = None
        self.poll_interval = poll_interval
        # Fixed for the lifetime of this coordinator; changing them reloads the entry.
        self.sensor_groups = selected_sensor_groups(entry.options)
        self.entry = entry
        self._backoff = ConnectionBackoff()
        transport = self.transport_profile
        self._host_id = transport.host_id if transport is not None else DeviceId.PHONE
        self._ninebot_optional_index = 0
        self._boards = BoardWatch()
        # Optional registers without a reply and when to try them again; survives reconnects.
        self._unanswered_until: dict[str, float] = {}
        # Set by pairing. Newer Xiaomi scooters know no pairing; there the key of their owner
        # takes its place.
        self._app_key: bytes | None = None
        self._pairing_completed = self.needs_login_key or bool(entry.data.get("paired", False))
        if stored_key := entry.data.get("app_key"):
            self._app_key = parse_app_key(stored_key)
        elif not self.needs_login_key:
            self._app_key = secrets.token_bytes(16)
            self._pairing_completed = False
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, "app_key": self._app_key.hex(), "paired": False})
        login_key = entry.data.get(CONF_LOGIN_KEY)
        self._login_key = parse_login_key(login_key) if login_key else None
        self._login_refusals = 0
        self._login_blocked = False
        self._miot_link: MiotLink | None = None
        self._next_property_read_at: dict[PropertyId, float] = {}
        self._property_findings: dict[str, dict[str, Any]] = {}
        self._module_version: str | None = None
        self._next_module_version_read_at = 0.0
        self._readings_moved_at = float("-inf")
        self._last_visit_at: datetime | None = None

        self._pairing_failed = False  # retained for older diagnostics; transient timeouts never set it
        self._last_transport_notice_at = 0.0
        self._transport_failures = 0
        self._command_lock = asyncio.Lock()
        self._client: BleakClient | None = None
        self._tx_char: Any | None = None
        self._rx_char: Any | None = None
        self._packet_queue: asyncio.Queue[NinebotPacket | None] = asyncio.Queue(maxsize=128)
        self._initial_telemetry: NinebotPacket | None = None
        self._rx_buffer = bytearray()
        self._crypto: NinebotCrypto | None = None
        self._legacy_link: LegacyM365Link | None = None
        self._session_ready = False
        self._pairing_serial: bytes | None = None
        self._pending_pair_confirmation: NinebotPacket | None = None
        self._pending_pair_ack: NinebotPacket | None = None
        self._last_services: tuple[str, ...] = ()
        self._last_characteristics: tuple[str, ...] = ()
        self._handshake_board = DeviceId.DASHBOARD
        # From the 0x5B reply: whether some host has already paired with the scooter.
        self._scooter_has_session_password: bool | None = None
        self._last_error: str | None = None
        self._last_telemetry_at: datetime | None = None
        self._telemetry_store = Store(hass, 1, storage_key(address), private=True)
        self._feedback_invitation = FeedbackInvitation(hass, entry.entry_id, address)
        self._save_pending = False
        self._last_speed_at: datetime | None = None
        self._setting_read_at: dict[str, datetime] = {}
        self._next_setting_read_at: dict[str, float] = {}
        self._empty_read_count = 0
        self._authentication_mode: str | None = None
        self._control_session_started_at: datetime | None = None
        self._stage = "idle"
        self._last_reply_command: str | None = None
        self._raw_notification_count = 0
        self._notification_callback_errors = 0
        self._rejected_crypto_frames = 0
        self._last_frame_issue: str | None = None
        self._disconnect_count = 0
        self._disconnect_cleanup_count = 0
        self._recovery_scan_count = 0
        self._existing_key_retries = 0
        self._extra_index = 0
        self._extra_supported: dict[str, bool] = {}
        self._extra_payload_lengths: dict[str, int] = {}
        # Board and register of every reply that could not be decoded; one warning each.
        self._reported_layouts: set[tuple[int, int]] = set()
        self._last_protocol = "BLE129/NinebotCrypto"
        self._retry_not_before = 0.0
        self._gatt_retry_cooldown = GATT_RETRY_COOLDOWN
        self._gatt_attempts = 0
        self._gatt_successes = 0
        self._gatt_last_duration_s: float | None = None
        self._gatt_last_failure: dict[str, Any] | None = None
        self._last_seen_rssi: int | None = None
        self._last_seen_scanner_source: str | None = None
        self._connected_scanner_source: str | None = None
        self._gatt_connected_at: float | None = None
        self._last_unexpected_session_duration_s: float | None = None
        self._scanner_last_seen: dict[str, tuple[float, int | None]] = {}
        self._scanner_avoid_until: dict[str, float] = {}
        self._scanner_short_disconnects: dict[str, int] = {}
        # Scanner failover needs hardware validation before it can replace
        # Home Assistant's default connection selection.
        self._enable_scanner_failover = False
        self._last_failure_snapshot: dict[str, Any] | None = None
        self._last_rejected_frame_counter16: int | None = None
        # An address from BLE history is not a connection invitation. Consume
        # only the BLEDevice from a *live* HA BluetoothServiceInfoBleak event.
        self._pending_ble_device: Any | None = None
        self._pending_ble_name: str | None = None
        self._crypto_name_source: str | None = None
        self._crypto_name_matches_saved: bool | None = None
        self._last_write_mode: str | None = None
        self._last_lock_status_word: int | None = None
        self._last_b0_lock_byte: int | None = None
        self._pending_seen_at = 0.0
        self._gatt_attempt_active = False
        self._rearm_task: asyncio.Task[None] | None = None
        self._shutting_down = False

        super().__init__(
            hass,
            _LOGGER,
            name=f"ninebot_e_scooters_{address}",
            update_interval=timedelta(seconds=poll_interval),
        )
