"""Read-only Ninebot control tables, ordered by target and register index.

Two generations share the word-addressed register file but not its layout:

Classic scooters (ES, E, F, Max G30, Max G2) keep ride data on the ESC 0x20
and battery data on the BMS 0x22. Every entry is listed with the same index
and width in at least one of
  ownbee/ninebot-ble, register.py at commit 1850351f (tested on an F series)
  Ninebot ES protocol PDF linked from the ScooterHacking wiki (nbdocs)
  https://nootnooot.codeberg.page/segway-ninebot-ble/devices/ (Max G2 commands)
The trip distance is left out of the classic map: the F series keeps it at
0xB9, the Max G2 at 0xB7.

The generation with a vehicle control unit (F3, Max G3) answers on VCU 0x16
and, where the pack has its own board, on battery 0x07. Index and width come
from the vendor command table of the F3; scales are the ones an F3 owner
compared with the vendor app:
  https://nootnooot.codeberg.page/segway-ninebot-ble/devices/ekickscooter-f3/
  https://github.com/BobMcGlobus/ha-ninebot/issues/9

The E2 Pro keeps the classic ESC layout but has no BMS on the bus; its map
reads the pack values from the ESC. See docs/E2_PRO_RESEARCH.md.

These definitions must never be passed to the Xiaomi 1S block decoder.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from ..data import ScooterData
from .packet import (
    CMD_READ,
    CMD_READ_ACK,
    DeviceId,
    NinebotPacket,
)

BYTES_PER_WORD = 2
SERIAL_LENGTH = 14
BATTERY_TEMPERATURE_OFFSET_C = 20
MISSING_TEMPERATURE_SENSOR = 0xFF
LOCKED_STATUS_BIT = 0x0002
# An erased or never written version word.
BLANK_VERSION_WORDS = (0x0000, 0xFFFF)
PERCENT_FIELDS = frozenset({"battery_percent", "battery_health_percent"})

Encoding = Literal[
    "unsigned", "signed", "version", "serial", "status",
    "temperatures",          # one byte per sensor, stored 20 degrees too high
    "celsius_bytes",         # one byte per sensor in plain degrees, 0xFF without sensor
]


@dataclass(frozen=True, slots=True)
class RegisterSpec:
    """Describe a block assembled from individual two-byte register words."""

    target: DeviceId
    index: int
    fields: tuple[str, ...]
    words: int = 1
    encoding: Encoding = "unsigned"
    scale: float = 1.0
    static: bool = False


@dataclass(frozen=True, slots=True)
class RegisterMap:
    """The registers one scooter generation is polled with."""

    protocol_label: str
    # Read on every poll; the first one also proves a resumed session.
    core: tuple[RegisterSpec, ...]
    # Read one per poll, in turn; a scooter may leave any of them unanswered.
    optional: tuple[RegisterSpec, ...]
    # The vendor app of the VCU generation fetches a block with one request.
    # Classic scooters are only documented with one word per request.
    reads_whole_blocks: bool = False

    @property
    def session_probe(self) -> RegisterSpec:
        """The register whose reply shows that the scooter serves this session."""
        return self.core[0]

    @property
    def provided_fields(self) -> frozenset[str]:
        """Every ScooterData field one of these registers can fill."""
        return frozenset(field for spec in (*self.core, *self.optional) for field in spec.fields)


ESC_STATUS = RegisterSpec(DeviceId.ESC, 0x1D, ("status_flags", "is_lock_on"), encoding="status")
ESC_SERIAL = RegisterSpec(DeviceId.ESC, 0x10, ("serial",), 7, "serial", static=True)
ESC_FIRMWARE = RegisterSpec(DeviceId.ESC, 0x1A, ("firmware_version",), encoding="version", static=True)
ESC_ERRORS = RegisterSpec(DeviceId.ESC, 0x1B, ("error_flags",))
ESC_WARNINGS = RegisterSpec(DeviceId.ESC, 0x1C, ("warning_flags",))
ESC_DISTANCE_LEFT = RegisterSpec(DeviceId.ESC, 0x25, ("distance_left_km",), scale=0.01)
ESC_ODOMETER = RegisterSpec(DeviceId.ESC, 0x29, ("odometer_km",), 2, scale=0.001)
ESC_TOTAL_RUNTIME = RegisterSpec(DeviceId.ESC, 0x32, ("total_runtime_s",), 2)
ESC_TOTAL_RIDETIME = RegisterSpec(DeviceId.ESC, 0x34, ("total_ridetime_s",), 2)
# S16 in the ES table; a parked scooter can be below freezing.
ESC_FRAME_TEMPERATURE = RegisterSpec(DeviceId.ESC, 0x3E, ("frame_temperature_c",),
                                     encoding="signed", scale=0.1)
ESC_AVERAGE_SPEED = RegisterSpec(DeviceId.ESC, 0x65, ("speed_average_kmh",), scale=0.1)
ESC_BLE_VERSION = RegisterSpec(DeviceId.ESC, 0x68, ("ble_version",), encoding="version", static=True)
# 0 drive, 1 eco, 2 sport: the numbering the Xiaomi 1S uses as well.
ESC_WORK_MODE = RegisterSpec(DeviceId.ESC, 0x75, ("work_mode",))

# Do not read controller 0x17: it contains the Bluetooth password.
CLASSIC_REGISTERS = RegisterMap(
    protocol_label="Ninebot chained crypto / word registers (read-only)",
    core=(
        RegisterSpec(DeviceId.BMS, 0x32, ("battery_percent",)),
        ESC_STATUS,
        RegisterSpec(DeviceId.BMS, 0x33, ("battery_current_a",), encoding="signed", scale=0.01),
        RegisterSpec(DeviceId.BMS, 0x34, ("battery_voltage_v",), scale=0.01),
        RegisterSpec(DeviceId.BMS, 0x35, ("battery_temperature_1_c", "battery_temperature_2_c"),
                     encoding="temperatures"),
    ),
    optional=(
        ESC_SERIAL,
        ESC_FIRMWARE,
        ESC_ERRORS,
        ESC_WARNINGS,
        ESC_DISTANCE_LEFT,
        ESC_ODOMETER,
        ESC_TOTAL_RUNTIME,
        ESC_TOTAL_RIDETIME,
        ESC_FRAME_TEMPERATURE,
        ESC_AVERAGE_SPEED,
        ESC_BLE_VERSION,
        ESC_WORK_MODE,
        RegisterSpec(DeviceId.BMS, 0x17, ("bms_version",), encoding="version", static=True),
        RegisterSpec(DeviceId.BMS, 0x18, ("battery_designed_capacity_ah",), scale=0.001, static=True),
        RegisterSpec(DeviceId.BMS, 0x1B, ("battery_charge_cycles",)),
        RegisterSpec(DeviceId.BMS, 0x1C, ("battery_charge_count",)),
        RegisterSpec(DeviceId.BMS, 0x31, ("battery_capacity_ah",), scale=0.001),
        RegisterSpec(DeviceId.BMS, 0x3B, ("battery_health_percent",)),
    ),
)

# The ride mode (0x70 counts eco, drive, sport) and the speed are left out:
# the two sources disagree on their index.
VCU_REGISTERS = RegisterMap(
    protocol_label="Ninebot chained crypto / VCU registers (read-only)",
    core=(
        RegisterSpec(DeviceId.VCU, 0x55, ("battery_percent",)),
        RegisterSpec(DeviceId.VCU, 0x5F, ("distance_left_km",), scale=0.01),
        RegisterSpec(DeviceId.VCU, 0x62, ("odometer_km",), 2, scale=0.1),
    ),
    optional=(
        # Not every model has a battery board at this address: a Max G3 stays silent.
        RegisterSpec(DeviceId.VCU_BATTERY, 0x59, ("battery_charge_cycles",)),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x5B, ("battery_capacity_ah",), scale=0.01),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x8C, ("battery_voltage_v",), scale=0.01),
        # This pack counts charging as positive; every other family counts it negative.
        RegisterSpec(DeviceId.VCU_BATTERY, 0x8D, ("battery_current_a",), encoding="signed", scale=-0.01),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x96, ("battery_temperature_1_c", "battery_temperature_2_c"),
                     encoding="celsius_bytes"),
        RegisterSpec(DeviceId.VCU, 0x10, ("serial",), 7, "serial", static=True),
        RegisterSpec(DeviceId.VCU, 0x58, ("error_flags",)),
        RegisterSpec(DeviceId.VCU, 0x59, ("warning_flags",)),
        RegisterSpec(DeviceId.VCU, 0x6B, ("frame_temperature_c",), encoding="signed", scale=0.1),
    ),
    reads_whole_blocks=True,
)

# The E2 Pro has no battery board on the bus (no answer from 0x22 to 0x25 or
# the VCU addresses): the ESC reports the pack. Every entry was read on an
# E2 Pro with ESC firmware 0x012B and compared with the ES table. The battery
# temperature (0x3F) is left out: it read 11 next to a frame at 16.0 degrees,
# which does not fit the 0.1 degree unit of the ES table.
E2_PRO_REGISTERS = RegisterMap(
    protocol_label="Ninebot chained crypto / E2 Pro ESC registers (read-only)",
    core=(
        RegisterSpec(DeviceId.ESC, 0x22, ("battery_percent",)),
        ESC_STATUS,
        # System voltage; with the motor idle it is the pack voltage.
        RegisterSpec(DeviceId.ESC, 0x47, ("battery_voltage_v",), scale=0.01),
        RegisterSpec(DeviceId.ESC, 0x26, ("speed_kmh",), encoding="signed", scale=0.1),
    ),
    optional=(
        ESC_SERIAL,
        ESC_FIRMWARE,
        ESC_ERRORS,
        ESC_WARNINGS,
        ESC_DISTANCE_LEFT,
        ESC_ODOMETER,
        ESC_TOTAL_RUNTIME,
        ESC_TOTAL_RIDETIME,
        ESC_FRAME_TEMPERATURE,
        ESC_AVERAGE_SPEED,
        RegisterSpec(DeviceId.ESC, 0x67, ("bms_version",), encoding="version", static=True),
        ESC_BLE_VERSION,
        ESC_WORK_MODE,
        # Quick block of the ES table: trip distance in 10 m, trip power-on time in s.
        RegisterSpec(DeviceId.ESC, 0xB9, ("trip_distance_m",), scale=10.0),
        RegisterSpec(DeviceId.ESC, 0xBA, ("uptime_s",)),
    ),
)

REGISTER_MAPS = (CLASSIC_REGISTERS, VCU_REGISTERS, E2_PRO_REGISTERS)
REGISTER_BY_ADDRESS = {
    (spec.target, spec.index): spec
    for register_map in REGISTER_MAPS
    for spec in (*register_map.core, *register_map.optional)
}


def apply_packet(data: ScooterData, packet: NinebotPacket) -> bool:
    """Decode only a complete read reply from the descriptor's own target."""
    spec = REGISTER_BY_ADDRESS.get((packet.source, packet.index))
    if (spec is None or packet.command not in (CMD_READ, CMD_READ_ACK)
            or packet.target not in (DeviceId.PHONE, DeviceId.PC)
            or len(packet.data) != spec.words * BYTES_PER_WORD):
        return False
    values = _decode(spec, packet.data)
    if values is None:
        return False
    for field, value in zip(spec.fields, values, strict=True):
        setattr(data, field, value)
    return True


def _decode(spec: RegisterSpec, raw: bytes) -> tuple[Any, ...] | None:
    """Return one value per field of the register, or None for an implausible reply."""
    if spec.encoding == "serial":
        serial = _decode_serial(raw)
        return None if serial is None else (serial,)
    if spec.encoding == "temperatures":
        return tuple(float(byte - BATTERY_TEMPERATURE_OFFSET_C) for byte in raw)
    if spec.encoding == "celsius_bytes":
        return tuple(None if byte == MISSING_TEMPERATURE_SENSOR else float(byte) for byte in raw)
    number = int.from_bytes(raw, "little", signed=spec.encoding == "signed")
    if spec.encoding == "version":
        return None if number in BLANK_VERSION_WORDS else (_format_version(number),)
    if spec.encoding == "status":
        return number, bool(number & LOCKED_STATUS_BIT)
    if spec.fields[0] in PERCENT_FIELDS and number > 100:
        return None
    return (number if spec.scale == 1.0 else number * spec.scale,)


def _decode_serial(raw: bytes) -> str | None:
    try:
        serial = raw.rstrip(b"\x00").decode("ascii")
    except UnicodeDecodeError:
        return None
    return serial if len(serial) == SERIAL_LENGTH and serial.isalnum() else None


def _format_version(word: int) -> str:
    """0x0128 is firmware 1.2.8: one byte major, then a nibble each for minor and patch."""
    return f"V{word >> 8}.{(word >> 4) & 0xF}.{word & 0xF}"
