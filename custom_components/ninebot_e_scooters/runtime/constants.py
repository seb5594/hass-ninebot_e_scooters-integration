"""Connection timing and the existing Xiaomi read schedule."""

from __future__ import annotations

import math
from typing import NamedTuple

from ..protocols.ninebot.packet import (
    DeviceId,
    RegisterReadSize,
    Xiaomi1sBmsRegister,
    Xiaomi1sDashboardRegister,
    Xiaomi1sEscRegister,
)

PAIRING_TIMEOUT = 75.0

STORED_KEY_RECOVERY_TIMEOUT = 35.0

PAIRING_REPLY_TIMEOUT = 0.85

PAIRING_RETRY_PAUSE = 0.15

PAIRING_RETRY_INTERVAL = 1.0

MAX_BLE129_PAYLOAD = 128

MAX_BLE129_BUFFER = 512

TELEMETRY_CACHE_SECONDS = 600

# Readings reach the disk at this pace; a clean stop or unload writes them at once.
TELEMETRY_SAVE_DELAY = 900

DIRECT_GATT_TIMEOUT = 18.0

GATT_RETRY_COOLDOWN = 5.0

STANDBY_POLL_INTERVAL = 30.0

# Seconds between two short visits to a newer Xiaomi scooter that is at rest, and how much
# later than that a visit may succeed before the scooter counts as out of range.
VISIT_INTERVAL = 300.0
VISIT_TOLERANCE = 120.0
# Such a scooter can refuse the right key once if it was only just switched on.
REFUSALS_UNTIL_KEY_IS_WRONG = 2

GATT_CLEANUP_COOLDOWN = 25.0

STALE_LINK_TIMEOUT = 10.0

MAX_ADVERTISEMENT_AGE = 5.0

SCANNER_RECENT_SECONDS = 20.0

SCANNER_ALTERNATIVE_MIN_RSSI = -85

SCANNER_SOURCE_COOLDOWN = 90.0

SHORT_SESSION_SECONDS = 120.0

# Versions, dates and serial numbers cannot change during a session: an update needs the
# Bluetooth connection for itself, a new battery or controller a scooter without power. So
# once they are known, one read per session is enough, and it waits until the session has
# proven stable.
ONCE_PER_SESSION = math.inf
KNOWN_STATIC_READ_DELAY = 60.0


class OptionalRead(NamedTuple):
    """A register of the M365 or M365 Pro that is read next to the core values."""

    name: str
    target: DeviceId
    register: int
    length: int
    field: str  # The reading it provides.
    pause: float  # Seconds until the next read.
    static: bool = False


# The firmware version comes with the serial number.
_SERIAL = OptionalRead(
    "serial", DeviceId.ESC, Xiaomi1sEscRegister.GENERAL_INFO, RegisterReadSize.GENERAL_INFO,
    field="serial", pause=300.0, static=True)
_MANUFACTURE_DATE = OptionalRead(
    "manufacture_date", DeviceId.BMS, Xiaomi1sBmsRegister.MANUFACTURE_DATE,
    RegisterReadSize.BMS_MANUFACTURE_DATE, field="battery_manufacture_date", pause=120.0, static=True)
_RIDE_MODE = OptionalRead(
    "ride_mode", DeviceId.ESC, Xiaomi1sEscRegister.WORK_MODE, RegisterReadSize.WORD,
    field="work_mode", pause=30.0)
_BATTERY_HEALTH = OptionalRead(
    "battery_health", DeviceId.BMS, Xiaomi1sBmsRegister.BATTERY_HEALTH, RegisterReadSize.WORD,
    field="battery_health_percent", pause=120.0)

M365_OPTIONAL_READS = (_SERIAL, _MANUFACTURE_DATE, _RIDE_MODE, _BATTERY_HEALTH)
M365_PRO_OPTIONAL_READS = (_SERIAL, _MANUFACTURE_DATE, _BATTERY_HEALTH)

EXTRA_READ_REGISTERS: tuple[tuple[str, int, int, int], ...] = (
    # On the first successful sessions prioritise readings requested by the
    # user. Only ONE optional request is issued after each core refresh.
    # Active control registers are read on their own refresh schedule below.
    ("controller_general_info", DeviceId.ESC, Xiaomi1sEscRegister.GENERAL_INFO, RegisterReadSize.GENERAL_INFO),
    ("ble_version_esc", DeviceId.ESC, Xiaomi1sEscRegister.BLE_VERSION, RegisterReadSize.WORD),
    ("bms_battery_health", DeviceId.BMS, Xiaomi1sBmsRegister.BATTERY_HEALTH, RegisterReadSize.WORD),
    ("bms_manufacture_date", DeviceId.BMS, Xiaomi1sBmsRegister.MANUFACTURE_DATE, RegisterReadSize.BMS_MANUFACTURE_DATE),
    ("esc_error_code", DeviceId.ESC, Xiaomi1sEscRegister.ERROR, RegisterReadSize.WORD),
    ("esc_warning_code", DeviceId.ESC, Xiaomi1sEscRegister.ALARM, RegisterReadSize.WORD),
    ("esc_status_word", DeviceId.ESC, Xiaomi1sEscRegister.STATUS_BITS, RegisterReadSize.WORD),
    # Some BLE129 variants may answer controller version reads from the BLE
    # module itself; if not, BLE version honestly remains unknown.
    ("ble_version_module", DeviceId.DASHBOARD, Xiaomi1sDashboardRegister.BLE_VERSION, RegisterReadSize.WORD),
    ("esc_warning_quick", DeviceId.ESC, Xiaomi1sEscRegister.QUICK_WARNING, RegisterReadSize.WORD),
    ("battery_cell_voltages", DeviceId.BMS, Xiaomi1sBmsRegister.CELL_VOLTAGES, RegisterReadSize.BMS_CELLS),
    ("bms_version", DeviceId.BMS, Xiaomi1sBmsRegister.VERSION_LEGACY, RegisterReadSize.WORD),
    ("bms_version_standard", DeviceId.BMS, Xiaomi1sBmsRegister.VERSION_STANDARD, RegisterReadSize.WORD),
    ("bms_status", DeviceId.BMS, Xiaomi1sBmsRegister.STATUS, RegisterReadSize.WORD),
    ("bms_charge_cycles", DeviceId.BMS, Xiaomi1sBmsRegister.CHARGE_CYCLES, RegisterReadSize.WORD),
)

STATIC_EXTRA_NAMES = frozenset({
    "controller_general_info", "ble_version_esc", "ble_version_module",
    "bms_version", "bms_version_standard", "bms_manufacture_date",
})
