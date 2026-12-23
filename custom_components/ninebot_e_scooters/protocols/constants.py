"""GATT identifiers and legacy wire constants without Home Assistant imports."""

from __future__ import annotations

from .ninebot.packet import Xiaomi1sBmsRegister, Xiaomi1sEscRegister

# Xiaomi Mijia authentication service used by newer BLE generations. The two
# handles a session on it would use next are research-only; see research.py.
AUTH_SERVICE_UUID = "0000fe95-0000-1000-8000-00805f9b34fb"

# M365/1S attribute IDs.
# Provenance is documented in ninebot/packet.py. The Ninebot ES table has
# different meanings at 0xB0/0x7B.
ATTR_GENERAL_INFO = Xiaomi1sEscRegister.GENERAL_INFO.value
ATTR_BMS_VERSION = Xiaomi1sBmsRegister.VERSION_STANDARD.value
ATTR_DISTANCE_LEFT = Xiaomi1sEscRegister.DISTANCE_LEFT.value
ATTR_BATTERY_INFO = Xiaomi1sBmsRegister.BATTERY_INFO.value
ATTR_BATTERY_CELL_VOLTAGES = Xiaomi1sBmsRegister.CELL_VOLTAGES.value
ATTR_TRIP_INFO = Xiaomi1sEscRegister.TRIP_INFO.value
ATTR_SPEED = Xiaomi1sEscRegister.QUICK_SPEED.value
ATTR_CRUISE = Xiaomi1sEscRegister.CRUISE.value
ATTR_TAIL_LIGHT = Xiaomi1sEscRegister.TAIL_LIGHT.value
ATTR_MOTOR_INFO = Xiaomi1sEscRegister.FAST_TELEMETRY.value
ATTR_GET_LOCK = Xiaomi1sEscRegister.LOCK_STATUS.value
ATTR_SUPPLEMENTARY = Xiaomi1sEscRegister.SUPPLEMENTARY_KERS.value
