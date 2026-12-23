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

The E2 Pro keeps the classic ESC layout and has its battery board at 0x07
with the layout of the VCU generation. See docs/E2_PRO_RESEARCH.md.

These definitions must never be passed to the Xiaomi 1S block decoder.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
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
# Digits of the finest scale below, 0.001.
SCALED_DECIMALS = 3

Encoding = Literal[
    "unsigned", "signed", "version", "serial", "status",
    "temperatures",          # one byte per sensor, stored 20 degrees too high
    "celsius_bytes",         # one byte per sensor in plain degrees, 0xFF without sensor
    "packed_date",           # (year - 2000) << 9 | month << 5 | day
    "millivolts",            # one word per cell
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
    # Ride mode names by register value; None keeps the Xiaomi 1S numbering.
    work_modes: Mapping[int, str] | None = None
    # ESC registers that lock and unlock when 1 is written to them; None when
    # writing them was not confirmed on this generation.
    lock_registers: tuple[int, int] | None = None

    @property
    def session_probe(self) -> RegisterSpec:
        """The register whose reply shows that the scooter serves this session."""
        return self.core[0]

    @property
    def provided_fields(self) -> frozenset[str]:
        """Every ScooterData field one of these registers can fill."""
        return frozenset(field for spec in (*self.core, *self.optional) for field in spec.fields)

    @property
    def writable_fields(self) -> frozenset[str]:
        """The ScooterData fields this generation can change."""
        return frozenset(("is_lock_on",) if self.lock_registers is not None else ())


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
ESC_SPEED = RegisterSpec(DeviceId.ESC, 0x26, ("speed_kmh",), encoding="signed", scale=0.1)
# The Xiaomi 1S counts 0 drive, 1 eco, 2 sport; the E2 Pro 0 walk, 1 drive,
# 2 sport, 3 eco. The E2 Pro acknowledges a write here but keeps its mode.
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

# Every entry was read on an E2 Pro with ESC firmware 0x012B and compared with
# the Segway app. Its battery board 0x07 follows the VCU generation's layout,
# but keeps the two temperatures in separate words and counts discharging as
# positive, as the classic BMS does.
E2_PRO_REGISTERS = RegisterMap(
    protocol_label="Ninebot chained crypto / E2 Pro ESC and battery registers (read-only)",
    core=(
        RegisterSpec(DeviceId.ESC, 0x22, ("battery_percent",)),
        ESC_STATUS,
        # System voltage; with the motor idle it is the pack voltage.
        RegisterSpec(DeviceId.ESC, 0x47, ("battery_voltage_v",), scale=0.01),
        ESC_SPEED,
        # A double press of the power button changes it.
        ESC_WORK_MODE,
        RegisterSpec(DeviceId.VCU_BATTERY, 0x8D, ("battery_current_a",), encoding="signed", scale=0.01),
    ),
    optional=(
        RegisterSpec(DeviceId.VCU_BATTERY, 0x0A, ("battery_manufacture_date",),
                     encoding="packed_date", static=True),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x13, ("battery_designed_capacity_ah",),
                     scale=0.01, static=True),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x59, ("battery_charge_cycles",)),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x5B, ("battery_capacity_ah",), scale=0.01),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x96, ("battery_temperature_1_c",), encoding="signed"),
        RegisterSpec(DeviceId.VCU_BATTERY, 0x97, ("battery_temperature_2_c",), encoding="signed"),
        RegisterSpec(DeviceId.VCU_BATTERY, 0xA0, ("battery_cell_voltages",), 10, "millivolts"),
        # Lifetime totals the app shows as output capacity and output energy.
        RegisterSpec(DeviceId.VCU_BATTERY, 0xE1, ("battery_capacity_delivered_ah",), 2, scale=0.001),
        RegisterSpec(DeviceId.VCU_BATTERY, 0xE3, ("battery_energy_delivered_wh",), 2),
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
        # Quick block of the ES table: trip distance in 10 m, trip power-on time in s.
        RegisterSpec(DeviceId.ESC, 0xB9, ("trip_distance_m",), scale=10.0),
        RegisterSpec(DeviceId.ESC, 0xBA, ("uptime_s",)),
    ),
    # Blocks of up to 16 words came back whole from the ESC and the battery board.
    reads_whole_blocks=True,
    work_modes={0: "walk", 1: "drive", 2: "sport", 3: "eco"},
    lock_registers=(0x70, 0x71),
)

REGISTER_MAPS = (CLASSIC_REGISTERS, VCU_REGISTERS, E2_PRO_REGISTERS)
# Two generations can read the same address differently, so a reply is
# decoded with the map of the scooter it came from.
ADDRESSES_BY_MAP = {
    register_map.protocol_label: {
        (spec.target, spec.index): spec for spec in (*register_map.core, *register_map.optional)
    }
    for register_map in REGISTER_MAPS
}
# Without a known map, the first map that names an address decides.
REGISTER_BY_ADDRESS: dict[tuple[int, int], RegisterSpec] = {}
for _addresses in ADDRESSES_BY_MAP.values():
    for _address, _spec in _addresses.items():
        REGISTER_BY_ADDRESS.setdefault(_address, _spec)


def apply_packet(
    data: ScooterData, packet: NinebotPacket, registers: RegisterMap | None = None
) -> bool:
    """Decode only a complete read reply from the descriptor's own target."""
    addresses = (REGISTER_BY_ADDRESS if registers is None
                 else ADDRESSES_BY_MAP[registers.protocol_label])
    spec = addresses.get((packet.source, packet.index))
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
    if spec.encoding == "millivolts":
        cells = tuple(int.from_bytes(raw[offset:offset + BYTES_PER_WORD], "little") / 1000
                      for offset in range(0, len(raw), BYTES_PER_WORD))
        return (cells,) if all(cells) else None
    number = int.from_bytes(raw, "little", signed=spec.encoding == "signed")
    if spec.encoding == "version":
        return None if number in BLANK_VERSION_WORDS else (_format_version(number),)
    if spec.encoding == "packed_date":
        made = _packed_date(number)
        return None if made is None else (made,)
    if spec.encoding == "status":
        return number, bool(number & LOCKED_STATUS_BIT)
    if spec.fields[0] in PERCENT_FIELDS and number > 100:
        return None
    if spec.scale == 1.0:
        return (number,)
    # 302 * 0.1 is 30.200000000000003, and 0 * -0.01 is -0.0 until 0.0 is added.
    return (round(number * spec.scale, SCALED_DECIMALS) + 0.0,)


def _decode_serial(raw: bytes) -> str | None:
    try:
        serial = raw.rstrip(b"\x00").decode("ascii")
    except UnicodeDecodeError:
        return None
    return serial if len(serial) == SERIAL_LENGTH and serial.isalnum() else None


def _packed_date(word: int) -> str | None:
    """2025-05-05 is 0x32A5: years since 2000, month and day in 7, 4 and 5 bits."""
    try:
        made = date(2000 + (word >> 9), (word >> 5) & 0x0F, word & 0x1F)
    except ValueError:
        return None
    return made.isoformat() if made <= date.today() else None


def _format_version(word: int) -> str:
    """0x0128 is firmware 1.2.8: one byte major, then a nibble each for minor and patch."""
    return f"V{word >> 8}.{(word >> 4) & 0xF}.{word & 0xF}"
