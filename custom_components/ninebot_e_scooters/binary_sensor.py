"""Binary sensor entities for the Ninebot E-Scooters integration."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import Platform
from homeassistant.helpers.entity import EntityCategory

from .coordinator import ScooterCoordinator
from .entity import ScooterEntity, async_remove_entities

# Binary sensors of earlier releases; their registry entries are cleaned up on setup.
# "problem" only repeated the undecoded status codes, "telemetry_stale" is covered
# by the value_is_cached attribute every measurement carries.
OBSOLETE_BINARY_SENSOR_KEYS = ("cruise_control", "lock", "problem", "telemetry_stale")

CONNECTION = BinarySensorEntityDescription(
    key="connected",
    translation_key="connected",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)

CHARGING = BinarySensorEntityDescription(
    key="charging",
    translation_key="charging",
    device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
)


async def async_setup_entry(
    hass,
    entry,
    async_add_entities,
) -> None:
    """Set up the scooter's binary sensors."""
    coordinator: ScooterCoordinator = entry.runtime_data
    provided = coordinator.provided_fields
    # The charging state comes from the battery current, which not every scooter reports.
    reports_current = provided is None or "battery_current_a" in provided

    # REMOVED: Keep an existing charging entity-registry entry when a model cannot provide it.
    # A missing platform entity is safer than silently breaking its stored entity ID.
    async_remove_entities(hass, Platform.BINARY_SENSOR, coordinator.address,
                          OBSOLETE_BINARY_SENSOR_KEYS)
    entities: list[BinarySensorEntity] = [ScooterConnectionSensor(coordinator)]
    if reports_current:
        entities.append(ScooterChargingSensor(coordinator))
    async_add_entities(entities)


class ScooterConnectionSensor(ScooterEntity, BinarySensorEntity):
    """Whether an authenticated Bluetooth session to the scooter is open."""

    entity_description = CONNECTION

    def __init__(self, coordinator: ScooterCoordinator) -> None:
        """Initialize the connection sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{CONNECTION.key}"

    @property
    def available(self) -> bool:
        """A switched-off scooter is a valid answer, not a missing one."""
        return True

    @property
    def is_on(self) -> bool:
        """Return True while the session can exchange telemetry."""
        client = self.coordinator._client
        return bool(self.coordinator._session_ready and client is not None and client.is_connected)


class ScooterChargingSensor(ScooterEntity, BinarySensorEntity):
    """Whether the scooter battery is currently being charged."""

    entity_description = CHARGING

    def __init__(self, coordinator: ScooterCoordinator) -> None:
        """Initialize the charging sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{CHARGING.key}"

    @property
    def available(self) -> bool:
        """Available when the battery current has been read at least once."""
        data = self.coordinator.data
        return data is not None and data.battery_current_a is not None

    @property
    def is_on(self) -> bool | None:
        """Negative current means energy flowing into the battery.

        An old reading is no proof of that: the scooter may have been unplugged while
        it was out of reach. "Not charging" stays, like every other remembered value.
        """
        data = self.coordinator.data
        if data is None or data.battery_current_a is None:
            return None
        charging = data.battery_current_a < 0
        if charging and not self.coordinator.telemetry_cache_valid:
            return None
        return charging
