"""Shared entity helpers for the Ninebot E-Scooters integration."""

from __future__ import annotations

from collections.abc import Iterable

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .helpers.compat import DeviceInfo, EntityNameFallback
from .const import DOMAIN, MANUFACTURER
from .coordinator import ScooterCoordinator


def async_remove_entities(
    hass: HomeAssistant, platform: str, address: str, keys: Iterable[str]
) -> None:
    """Drop registry entries this scooter no longer provides.

    Covers entities removed in an update as well as optional sensors the user
    switched off, so neither lingers as "no longer provided" on the device page.
    """
    registry = entity_registry.async_get(hass)
    for key in keys:
        entity_id = registry.async_get_entity_id(platform, DOMAIN, f"{address}_{key}")
        if entity_id is not None:
            registry.async_remove(entity_id)


def async_enable_entities(
    hass: HomeAssistant, platform: str, address: str, keys: Iterable[str]
) -> None:
    """Enable entries an earlier release or model created disabled and that now start enabled.

    Only entries the integration disabled change; one the user disabled stays so.
    Home Assistant answers with another reload of the config entry half a minute later.
    """
    registry = entity_registry.async_get(hass)
    for key in keys:
        entity_id = registry.async_get_entity_id(platform, DOMAIN, f"{address}_{key}")
        if entity_id is None:
            continue
        entry = registry.async_get(entity_id)
        if entry is not None and entry.disabled_by is entity_registry.RegistryEntryDisabler.INTEGRATION:
            registry.async_update_entity(entity_id, disabled_by=None)


def async_setup_controls(
    hass: HomeAssistant,
    coordinator: ScooterCoordinator,
    platform: str,
    entities: list,
    async_add_entities,
) -> None:
    """Add write controls only for scooters whose protocol can carry them.

    A family read through a word-register map gets only the controls its map
    can write; existing entries for unsupported controls remain in the registry.
    """
    if coordinator.provided_fields is None:
        async_add_entities(entities)
        return
    writable = coordinator.transport_profile.registers.writable_fields
    # REMOVED: Do not delete existing control entries when a model does not expose a write field.
    # Dashboards and automations can still reference those stable entity IDs.
    if kept := [entity for entity in entities if entity.control_field in writable]:
        async_add_entities(kept)


class ScooterEntity(EntityNameFallback, CoordinatorEntity[ScooterCoordinator]):
    """Base class for scooter entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ScooterCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            # Newer Xiaomi scooters all advertise the same technical name.
            name=(coordinator.display_model if coordinator.needs_login_key
                  else coordinator.device_name),
            manufacturer=coordinator._model_identification.brand or MANUFACTURER,
            model=coordinator.display_model,
            connections={("bluetooth", coordinator.address)},
            sw_version=(
                coordinator.data.firmware_version
                if coordinator.data
                else None
            ),
        )
