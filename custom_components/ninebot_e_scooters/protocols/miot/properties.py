"""Which MIoT properties are read, and which reading each of them fills.

Xiaomi publishes no property list for these models. Independent projects found the same
one on real scooters, with the same types and scales:

  4 Pro (2nd Gen)  mehesbalazs/xiaomi-scooter-4-pro-2
  5                desperado0044/xiaomi-scooter-link
  5 Pro            KuziaMother/SCOOTER_5_PRO, desperado0044/xiaomi-scooter-link
  5 Max            adrisg/ha-scooter, Gadgetbridge, desperado0044/xiaomi-scooter-link

The 4 Ultra has the same maker and Bluetooth module as the 4 Pro (2nd Gen), but nobody has
published a reading of it yet. The scooter names the type of every value, so a reply of
another type, or one no scooter can produce, is dropped instead of shown.
See docs/XIAOMI_KEY_LOGIN.md for what is known about each model.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from ..data import ScooterData
from .frames import PropertyId, PropertyReply, ValueType

# Digits of the finest scale below, 0.001.
SCALED_DECIMALS = 3
MAX_TEXT_LENGTH = 40
# 4.7 is a string of hex digits; the first six count the energy taken from the battery in Wh.
LIFETIME_ENERGY_DIGITS = 6

Bounds = tuple[float, float]
PERCENT: Bounds = (0, 100)
CELSIUS: Bounds = (-40, 125)
VOLTS: Bounds = (10, 100)
AMPERES: Bounds = (-100, 100)
AMPERE_HOURS: Bounds = (0, 100)
KILOMETERS_PER_HOUR: Bounds = (0, 100)
KILOMETERS_LEFT: Bounds = (0, 300)
KILOMETERS: Bounds = (0, 1_000_000)
METERS: Bounds = (0, 1_000_000)
ONE_BYTE: Bounds = (0, 0xFF)

Encoding = Literal["number", "text", "lifetime_energy"]


@dataclass(frozen=True, slots=True)
class PropertySpec:
    """One property, the reading it fills and what a believable value looks like."""

    address: PropertyId
    field: str
    value_type: ValueType
    scale: float = 1.0
    # Smallest and largest believable number, in the unit of the reading.
    bounds: Bounds | None = None
    encoding: Encoding = "number"
    # Never changes, so one reading is enough.
    static: bool = False

    def decode(self, reply: PropertyReply) -> Any | None:
        """Return the reading, or None for a value that cannot be what this map expects."""
        if reply.value is None or reply.value_type is not self.value_type:
            return None
        if self.encoding == "text":
            return _readable_text(reply.value)
        if self.encoding == "lifetime_energy":
            return _lifetime_energy_wh(reply.value)
        if self.value_type is ValueType.BOOL:
            return reply.value
        lowest, highest = self.bounds
        number = reply.value if self.scale == 1.0 else round(reply.value * self.scale, SCALED_DECIMALS)
        # A comparison with NaN is never true, so a broken float is dropped here as well.
        return number if lowest <= number <= highest else None


def _readable_text(value: str) -> str | None:
    return value if value.isprintable() and 0 < len(value) <= MAX_TEXT_LENGTH else None


def _lifetime_energy_wh(value: str) -> int | None:
    digits = value[:LIFETIME_ENERGY_DIGITS]
    try:
        return int(digits, 16) if len(digits) == LIFETIME_ENERGY_DIGITS else None
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class PropertyMap:
    """The properties one scooter generation is polled with; the counterpart of RegisterMap."""

    protocol_label: str
    # Read on every poll. As long as none of these changes, the scooter may be switched off.
    core: tuple[PropertySpec, ...]
    # Read less often; a scooter may lack any of them.
    optional: tuple[PropertySpec, ...]
    # Ride mode names by the number the scooter reports.
    work_modes: Mapping[int, str]
    # Readings that come from a plain characteristic instead of a property.
    plain_fields: frozenset[str] = frozenset()
    _by_address: dict[PropertyId, PropertySpec] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Index the properties by their address."""
        object.__setattr__(self, "_by_address", {
            spec.address: spec for spec in (*self.core, *self.optional)})

    @property
    def provided_fields(self) -> frozenset[str]:
        """Every ScooterData field this map can fill."""
        return self.plain_fields.union(spec.field for spec in self._by_address.values())

    @property
    def writable_fields(self) -> frozenset[str]:
        """Nothing: these scooters are only read."""
        return frozenset()

    def apply(self, data: ScooterData, reply: PropertyReply) -> PropertySpec | None:
        """Store a believable value and return its property, None if nothing was stored."""
        spec = self._by_address.get(reply.address)
        if spec is None or (value := spec.decode(reply)) is None:
            return None
        setattr(data, spec.field, value)
        return spec


def _static_text(service: int, number: int, name: str) -> PropertySpec:
    return PropertySpec(PropertyId(service, number), name, ValueType.STRING,
                        encoding="text", static=True)


# The scooter sends measurements as floats in hundredths: 46.8 V arrive as 4680.0.
# Never add 3.6 or 4.6 to a map: the first one is the pairing secret of the owner, the
# second one resets the scooter. The speed while riding is not available as a property.
KEY_LOGIN_PROPERTIES = PropertyMap(
    protocol_label="Xiaomi key login / MIoT properties (read-only)",
    core=(
        PropertySpec(PropertyId(1, 2), "battery_percent", ValueType.UINT8, bounds=PERCENT),
        PropertySpec(PropertyId(1, 4), "battery_voltage_v", ValueType.FLOAT, 0.01, VOLTS),
        # Negative while charging, like every other family of this integration.
        PropertySpec(PropertyId(1, 5), "battery_current_a", ValueType.FLOAT, 0.01, AMPERES),
        PropertySpec(PropertyId(3, 10), "is_charging", ValueType.BOOL),
        PropertySpec(PropertyId(1, 7), "distance_left_km", ValueType.FLOAT, 0.01, KILOMETERS_LEFT),
        # Always in kilometers, whatever unit the display shows.
        PropertySpec(PropertyId(2, 6), "odometer_km", ValueType.FLOAT, 0.01, KILOMETERS),
    ),
    optional=(
        PropertySpec(PropertyId(1, 1), "work_mode", ValueType.UINT8, bounds=ONE_BYTE),
        PropertySpec(PropertyId(1, 3), "battery_capacity_ah", ValueType.UINT16, 0.001, AMPERE_HOURS),
        PropertySpec(PropertyId(1, 8), "error_flags", ValueType.UINT8, bounds=ONE_BYTE),
        # Hundredths of a kilometer; the sensor counts meters.
        PropertySpec(PropertyId(1, 9), "trip_distance_m", ValueType.FLOAT, 10.0, METERS),
        PropertySpec(PropertyId(2, 1), "speed_average_kmh", ValueType.FLOAT, 0.01, KILOMETERS_PER_HOUR),
        PropertySpec(PropertyId(3, 2), "battery_temperature_1_c", ValueType.INT8, bounds=CELSIUS),
        PropertySpec(PropertyId(3, 3), "frame_temperature_c", ValueType.INT8, bounds=CELSIUS),
        PropertySpec(PropertyId(3, 11), "battery_charge_cycles", ValueType.UINT8, bounds=ONE_BYTE),
        PropertySpec(PropertyId(3, 12), "battery_health_percent", ValueType.UINT8, bounds=PERCENT),
        PropertySpec(PropertyId(4, 7), "battery_energy_delivered_wh", ValueType.STRING,
                     encoding="lifetime_energy"),
        _static_text(4, 3, "bms_version"),
        _static_text(4, 4, "serial"),
        _static_text(4, 5, "firmware_version"),
    ),
    # 4 is a mode no scooter was sold with.
    work_modes={2: "drive", 3: "sport", 11: "walk"},
    plain_fields=frozenset({"ble_version"}),
)
