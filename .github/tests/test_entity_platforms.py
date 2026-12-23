"""Set up the entity platforms against Home Assistant doubles.

Each scooter family gets the entities its protocol can fill: a scooter read
through a register map without a battery board gets no battery current or
cell voltages, and read-only families get no controls at all.
"""

import asyncio
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
import importlib
# REMOVED: The device deletion lifecycle test belongs to a separate change.
# importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from protocol_scope import UTC
from test_runtime_import import runtime  # noqa: F401  (fixture)

PACKAGE = "custom_components.ninebot_e_scooters"
PACKAGE_PATH = Path(__file__).resolve().parents[2] / "custom_components" / "ninebot_e_scooters"
ADDRESS = "AA:BB:CC:DD:EE:FF"


class _Names(type):
    """Stand-in for HA's string enums: every member is its own lower-case name."""

    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return name.lower()


@dataclass(frozen=True, kw_only=True)
class EntityDescription:
    key: str
    translation_key: str | None = None
    device_class: Any = None
    entity_category: Any = None
    entity_registry_enabled_default: bool = True
    entity_registry_visible_default: bool = True
    suggested_display_precision: int | None = None
    suggested_unit_of_measurement: Any = None
    native_unit_of_measurement: Any = None
    state_class: Any = None
    options: Any = None
    icon: Any = None


class Entity:
    _name_translation_key = None
    _attr_unique_id = None

    @property
    def unique_id(self):
        return self._attr_unique_id


class CoordinatorEntity(Entity):
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator


class RegistryEntryDisabler:
    INTEGRATION = "integration"
    USER = "user"


class EntityRegistry:
    def __init__(self):
        self.entities = {}
        self.disabled_by = {}
        self.removed = []

    def add(self, platform, unique_id, disabled_by=None):
        entity_id = f"{platform}.{unique_id.replace(':', '').lower()}"
        self.entities[(platform, unique_id)] = entity_id
        self.disabled_by[entity_id] = disabled_by
        return entity_id

    def async_get(self, entity_id):
        return SimpleNamespace(disabled_by=self.disabled_by[entity_id])

    def async_update_entity(self, entity_id, *, disabled_by):
        self.disabled_by[entity_id] = disabled_by

    def async_get_entity_id(self, platform, domain, unique_id):
        assert domain == "ninebot_e_scooters"
        return self.entities.get((platform, unique_id))

    def async_remove(self, entity_id):
        self.removed.append(entity_id)


@pytest.fixture
def platforms(runtime, monkeypatch):  # noqa: F811
    """Import the real platform modules; return a factory of set-up scooters."""

    def module(name, **attributes):
        value = ModuleType(name)
        value.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, value)
        return value

    registry = EntityRegistry()
    module("homeassistant.helpers.entity", Entity=Entity, EntityCategory=_Names("EntityCategory", (), {}))
    entity_registry = module("homeassistant.helpers.entity_registry", async_get=lambda hass: registry,
                             RegistryEntryDisabler=RegistryEntryDisabler)
    monkeypatch.setattr(sys.modules["homeassistant.helpers"], "entity_registry", entity_registry, raising=False)
    monkeypatch.setattr(sys.modules["homeassistant.helpers.update_coordinator"], "CoordinatorEntity",
                        CoordinatorEntity, raising=False)
    const = sys.modules["homeassistant.const"]
    for name in ("UnitOfElectricCurrent", "UnitOfElectricPotential", "UnitOfEnergy", "UnitOfLength",
                 "UnitOfPower",
                 "UnitOfSpeed", "UnitOfTemperature", "UnitOfTime"):
        monkeypatch.setattr(const, name, _Names(name, (), {}), raising=False)
    monkeypatch.setattr(const, "PERCENTAGE", "%", raising=False)
    monkeypatch.setattr(const, "EVENT_HOMEASSISTANT_STARTED", "homeassistant_started", raising=False)
    module("homeassistant.components.sensor", SensorEntity=type("SensorEntity", (), {}),
           SensorEntityDescription=EntityDescription,
           SensorDeviceClass=_Names("SensorDeviceClass", (), {}),
           SensorStateClass=_Names("SensorStateClass", (), {}))
    module("homeassistant.components.binary_sensor", BinarySensorEntity=type("BinarySensorEntity", (), {}),
           BinarySensorEntityDescription=EntityDescription,
           BinarySensorDeviceClass=_Names("BinarySensorDeviceClass", (), {}))
    for platform, entity in (("lock", "LockEntity"), ("switch", "SwitchEntity"), ("select", "SelectEntity")):
        module(f"homeassistant.components.{platform}", **{entity: type(entity, (), {})})
    module("homeassistant.components.frontend", add_extra_js_url=lambda hass, url: None)
    module("homeassistant.helpers.event", async_track_time_interval=lambda *args, **kwargs: None)
    module("homeassistant.loader", async_get_integration=None)
    monkeypatch.setattr(sys.modules["homeassistant.core"], "callback", lambda function: function, raising=False)
    for name in ("helpers.compat", "entity", "sensor", "binary_sensor", "lock", "switch", "select"):
        monkeypatch.delitem(sys.modules, f"{PACKAGE}.{name}", raising=False)
    loaded = {name: importlib.import_module(f"{PACKAGE}.{name}")
              for name in ("sensor", "binary_sensor", "lock", "switch", "select")}

    def set_up(model, options=None, **entry_data):
        coordinator, _updates = runtime(model, **entry_data)
        if options is not None:
            coordinator.entry.options = {**coordinator.entry.options, **options}
        entry = SimpleNamespace(runtime_data=coordinator, options=coordinator.entry.options)
        added = {}
        for name, platform in loaded.items():
            asyncio.run(platform.async_setup_entry(
                None, entry, lambda entities, name=name: added.setdefault(name, []).extend(entities)))
        return coordinator, added

    return SimpleNamespace(modules=loaded, registry=registry, set_up=set_up)


# REMOVED: The device deletion lifecycle test belongs to a separate change.
# def _integration(monkeypatch):
#     """Load the package __init__ itself, which the conftest leaves unexecuted."""
#     spec = importlib.util.spec_from_file_location(
#         PACKAGE, PACKAGE_PATH / "__init__.py", submodule_search_locations=[str(PACKAGE_PATH)])
#     package = importlib.util.module_from_spec(spec)
#     monkeypatch.setitem(sys.modules, PACKAGE, package)
#     spec.loader.exec_module(package)
#     return package


ALL_GROUPS = {"sensor_groups": ["riding", "temperatures", "battery_health", "device_info", "status_codes"]}
E2_PRO_SENSORS = {
    "battery_percent", "battery_voltage", "odometer", "remaining_range", "speed", "average_speed", "trip_distance", "work_mode", "uptime",
    "total_runtime", "total_ridetime", "frame_temperature",
    "firmware_version", "bms_version", "ble_version", "serial",
    "error_flags", "warning_flags", "status_flags",
    "battery_current", "battery_power", "battery_capacity", "battery_designed_capacity",
    "battery_charge_cycles", "battery_manufacture_date", "battery_temperature_1", "battery_temperature_2",
    "battery_capacity_delivered", "battery_energy_delivered",
    *(f"cell_{cell}" for cell in range(1, 11)), "cell_max_voltage", "cell_min_voltage", "cell_voltage_delta",
}


def keys(entities):
    return {entity.entity_description.key for entity in entities}


def test_every_sensor_names_fields_scooter_data_has(platforms):
    sensor = platforms.modules["sensor"]
    known = {field.name for field in fields(sensor.ScooterData)} | {
        name for name in dir(sensor.ScooterData) if not name.startswith("_")}
    for description in sensor.SENSORS:
        assert set(sensor.sensor_fields(description.key)) <= known, description.key


def test_e2_pro_gets_only_the_entities_its_registers_fill(platforms):
    for platform, unique_id in (("sensor", f"{ADDRESS}_reference_range"),
                                ("switch", f"{ADDRESS}_tail_light"), ("select", f"{ADDRESS}_ride_mode_control")):
        platforms.registry.add(platform, unique_id)
    _coordinator, added = platforms.set_up("Ninebot E2 Pro", ALL_GROUPS)
    assert keys(added["sensor"]) == E2_PRO_SENSORS
    assert {entity.entity_description.key for entity in added["binary_sensor"]} == {"connected", "charging"}
    assert [entity.control_field for entity in added["lock"]] == ["is_lock_on"]
    assert "switch" not in added and "select" not in added
    # REMOVED: Unsupported model fields must not remove existing registry IDs.
    # assert set(platforms.registry.removed) == set(platforms.registry.entities.values())
    assert platforms.registry.removed == []


def test_e2_pro_starts_with_every_sensor_enabled(platforms):
    _coordinator, added = platforms.set_up("Ninebot E2 Pro", ALL_GROUPS)
    assert all(entity.entity_description.entity_registry_enabled_default for entity in added["sensor"])


def test_main_readings_are_sensors_and_details_are_diagnostics(platforms):
    _coordinator, added = platforms.set_up("Ninebot E2 Pro", ALL_GROUPS)
    primary = {entity.entity_description.key for platform in ("sensor", "binary_sensor")
               for entity in added[platform] if entity.entity_description.entity_category is None}
    assert primary == {"battery_percent", "battery_power", "odometer", "remaining_range", "speed",
                       "average_speed", "trip_distance", "work_mode", "battery_temperature_1",
                       "battery_temperature_2", "frame_temperature", "charging"}


def test_cells_an_earlier_release_disabled_are_enabled_again(platforms):
    cell = platforms.registry.add("sensor", f"{ADDRESS}_cell_1", RegistryEntryDisabler.INTEGRATION)
    flags = platforms.registry.add("sensor", f"{ADDRESS}_error_flags", RegistryEntryDisabler.USER)
    platforms.set_up("Ninebot E2 Pro", ALL_GROUPS)
    assert platforms.registry.disabled_by[cell] is None
    assert platforms.registry.disabled_by[flags] == RegistryEntryDisabler.USER


def test_sensors_of_a_scooter_without_its_key_are_enabled_later(platforms):
    """Home Assistant reloads the entry after that, which would close the question for the key."""
    model = "Xiaomi Electric Scooter 4 Ultra"
    reported = platforms.registry.add("sensor", f"{ADDRESS}_remaining_range", RegistryEntryDisabler.INTEGRATION)
    platforms.set_up(model)
    assert platforms.registry.disabled_by[reported] == RegistryEntryDisabler.INTEGRATION
    platforms.set_up(model, data={"login_key": "ab" * 32})
    assert platforms.registry.disabled_by[reported] is None


def test_status_codes_start_hidden(platforms):
    _coordinator, added = platforms.set_up("Ninebot E2 Pro", ALL_GROUPS)
    hidden = {entity.entity_description.key for entity in added["sensor"]
              if not entity.entity_description.entity_registry_visible_default}
    assert hidden == {"error_flags", "warning_flags", "status_flags"}


def test_xiaomi_keeps_its_disabled_sensors(platforms):
    _coordinator, added = platforms.set_up("Mi Electric Scooter 1S", ALL_GROUPS)
    disabled = {entity.entity_description.key for entity in added["sensor"]
                if not entity.entity_description.entity_registry_enabled_default}
    assert {"remaining_range", "serial", "cell_1"} <= disabled


def test_classic_ninebot_keeps_battery_board_values_and_drops_controls(platforms):
    _coordinator, added = platforms.set_up("Ninebot F40", ALL_GROUPS)
    sensors = keys(added["sensor"])
    assert {"battery_current", "battery_power", "battery_temperature_1", "battery_charge_cycles"} <= sensors
    assert not {"trip_distance", "uptime", "cell_1", "battery_manufacture_date", "bms_status_flags"} & sensors
    assert keys(added["binary_sensor"]) == {"connected", "charging"}
    assert "lock" not in added


def test_xiaomi_keeps_every_sensor_and_control(platforms):
    _coordinator, added = platforms.set_up("Mi Electric Scooter 1S", ALL_GROUPS)
    assert keys(added["sensor"]) == {description.key for description in platforms.modules["sensor"].SENSORS}
    assert keys(added["binary_sensor"]) == {"connected", "charging"}
    assert [len(added[name]) for name in ("lock", "switch", "select")] == [1, 2, 2]


def test_switched_off_groups_are_removed_from_the_registry(platforms):
    platforms.registry.add("sensor", f"{ADDRESS}_frame_temperature")
    _coordinator, added = platforms.set_up("Ninebot E2 Pro", {"sensor_groups": []})
    assert keys(added["sensor"]) == {"battery_percent", "battery_voltage", "battery_current", "battery_power",
                                     "battery_capacity", "odometer", "remaining_range"}
    assert platforms.registry.removed == ["sensor.aabbccddeeff_frame_temperature"]


@pytest.mark.parametrize(("raw", "mode"), [
    pytest.param(0, "walk", id="walk"),
    pytest.param(1, "drive", id="drive"),
    pytest.param(2, "sport", id="sport"),
    pytest.param(3, "eco", id="eco"),
    pytest.param(4, None, id="unknown"),
])
def test_e2_pro_names_the_work_mode_with_its_own_numbering(platforms, raw, mode):
    coordinator, added = platforms.set_up("Ninebot E2 Pro", ALL_GROUPS)
    coordinator.data = platforms.modules["sensor"].ScooterData(work_mode=raw)
    work_mode = next(entity for entity in added["sensor"] if entity.entity_description.key == "work_mode")
    assert work_mode.native_value == mode
    assert mode is None or mode in work_mode.entity_description.options


def test_sensor_values_attributes_and_availability(platforms):
    sensor = platforms.modules["sensor"]
    coordinator, added = platforms.set_up("Mi Electric Scooter 1S", ALL_GROUPS)
    by_key = {entity.entity_description.key: entity for entity in added["sensor"]}
    assert not by_key["battery_percent"].available
    assert by_key["battery_percent"].native_value is None
    assert by_key["battery_percent"].extra_state_attributes is None
    coordinator.data = sensor.ScooterData(
        battery_percent=50, battery_voltage_v=40.0, battery_current_a=-2.0,
        battery_cell_voltages=(4.0, 4.1, 3.9), status_flags=0x0800, work_mode=2,
        battery_manufacture_date="2021-03-04")
    assert by_key["battery_percent"].available
    assert by_key["battery_power"].native_value == -80.0
    assert by_key["cell_2"].native_value == 4.1
    assert by_key["cell_10"].native_value is None
    assert by_key["cell_voltage_delta"].native_value == pytest.approx(0.2)
    assert by_key["status_flags"].native_value == "0x0800"
    assert by_key["error_flags"].native_value is None
    assert by_key["work_mode"].native_value == "sport"
    assert str(by_key["battery_manufacture_date"].native_value) == "2021-03-04"
    assert by_key["reference_range"].native_value == 15.0
    for entity in added["sensor"]:
        assert entity.unique_id == f"{ADDRESS}_{entity.entity_description.key}"
        entity.native_value  # every value function copes with a partly known scooter


def test_cell_voltages_show_millivolts(platforms):
    """Healthy cells differ by a few millivolts, which one decimal would show as 0.0 V."""
    precision = {description.key: description.suggested_display_precision
                 for description in platforms.modules["sensor"].SENSORS}
    cells = {key for key in precision if key.startswith("cell_")}
    assert len(cells) == 13
    assert {precision[key] for key in cells} == {3}
    assert precision["battery_voltage"] == 1


def test_a_live_reading_keeps_its_attributes_from_poll_to_poll(platforms):
    """Home Assistant records a sensor again as soon as one of its attributes changes."""
    coordinator, added = platforms.set_up("Ninebot Max G2")
    battery = next(entity for entity in added["sensor"] if entity.entity_description.key == "battery_percent")
    coordinator.data = platforms.modules["sensor"].ScooterData(battery_percent=80)
    coordinator._session_ready = coordinator.last_update_success = True
    coordinator._client = SimpleNamespace(is_connected=True)

    now = datetime.now(UTC)
    coordinator._last_telemetry_at = now - timedelta(seconds=10)
    earlier = battery.extra_state_attributes
    coordinator._last_telemetry_at = now
    assert battery.extra_state_attributes == earlier == {"value_is_cached": False}


@pytest.mark.parametrize(("session_ready", "age"), [
    pytest.param(False, timedelta(seconds=10), id="link-lost"),
    pytest.param(True, timedelta(minutes=11), id="scooter-in-standby"),
])
def test_a_remembered_reading_says_when_it_was_taken(platforms, session_ready, age):
    coordinator, added = platforms.set_up("Ninebot E2 Pro")
    battery = next(entity for entity in added["sensor"] if entity.entity_description.key == "battery_percent")
    coordinator.data = platforms.modules["sensor"].ScooterData(battery_percent=80)
    coordinator._session_ready, coordinator.last_update_success = session_ready, True
    coordinator._client = SimpleNamespace(is_connected=session_ready)
    coordinator._last_telemetry_at = datetime.now(UTC) - age
    assert battery.extra_state_attributes == {
        "value_is_cached": True, "last_live_telemetry": coordinator._last_telemetry_at.isoformat()}


def test_charging_and_connection_follow_the_session(platforms):
    sensor = platforms.modules["sensor"]
    coordinator, added = platforms.set_up("Mi Electric Scooter 1S")
    connected, charging = added["binary_sensor"]
    assert connected.available and connected.is_on is False
    assert not charging.available and charging.is_on is None
    coordinator._session_ready = True
    coordinator._client = SimpleNamespace(is_connected=True)
    coordinator._last_telemetry_at = datetime.now(UTC)
    coordinator.data = sensor.ScooterData(battery_current_a=-1.5)
    assert connected.is_on is True
    assert charging.available and charging.is_on is True
    coordinator.data = sensor.ScooterData(battery_current_a=0.4)
    assert charging.is_on is False


@pytest.mark.parametrize(("current", "state"), [
    pytest.param(-1.5, None, id="out-of-reach-since-charging"),
    pytest.param(0.0, False, id="parked"),
])
def test_an_old_reading_no_longer_claims_that_the_scooter_charges(platforms, current, state):
    """It may have been unplugged long ago, and nobody would be told that charging ended."""
    coordinator, added = platforms.set_up("Mi Electric Scooter 1S")
    _connected, charging = added["binary_sensor"]
    coordinator._last_telemetry_at = datetime.now(UTC) - timedelta(minutes=11)
    coordinator.data = platforms.modules["sensor"].ScooterData(battery_current_a=current)
    assert charging.is_on is state


def test_controls_call_the_coordinator_and_reject_unknown_options(platforms):
    coordinator, added = platforms.set_up("Mi Electric Scooter 1S")
    calls = []

    def recorder(name):
        async def record(value):
            calls.append((name, value))
        return record

    for name in ("async_set_lock", "async_set_cruise", "async_set_tail_light",
                 "async_set_kers_mode", "async_set_ride_mode"):
        setattr(coordinator, name, recorder(name))
    lock, (tail_light, cruise), (kers, ride_mode) = added["lock"][0], added["switch"], added["select"]
    assert lock.is_locked is None and tail_light.is_on is None
    assert kers.current_option is None and ride_mode.current_option is None
    assert not lock.available and not tail_light.available and not kers.available and not ride_mode.available

    async def operate():
        await lock.async_lock()
        await lock.async_unlock()
        await tail_light.async_turn_on()
        await cruise.async_turn_off()
        await kers.async_select_option(kers._attr_options[0])
        await ride_mode.async_select_option(ride_mode._attr_options[-1])
        with pytest.raises(ValueError):
            await kers.async_select_option("turbo")
        with pytest.raises(ValueError):
            await ride_mode.async_select_option("turbo")

    asyncio.run(operate())
    assert [name for name, _value in calls] == [
        "async_set_lock", "async_set_lock", "async_set_tail_light", "async_set_cruise",
        "async_set_kers_mode", "async_set_ride_mode"]
    assert [value for name, value in calls[:4]] == [True, False, True, False]


# REMOVED: Keep config-entry deletion separate from this model-support change.
# @pytest.mark.parametrize(("identifier", "removes_entry"), [
#     pytest.param(ADDRESS.lower(), True, id="the-scooter-itself"),
#     pytest.param("11:22:33:44:55:66", False, id="a-leftover-device"),
# ])
# def test_deleting_a_device_from_its_page(platforms, monkeypatch, identifier, removes_entry):
#     integration = _integration(monkeypatch)
#     removed, scheduled = [], []
#
#     async def remove(entry_id):
#         removed.append(entry_id)
#
#     hass = SimpleNamespace(config_entries=SimpleNamespace(async_remove=remove),
#                            async_create_task=lambda coroutine: scheduled.append(coroutine))
#     entry = SimpleNamespace(entry_id="entry-1", data={"address": ADDRESS})
#     device = SimpleNamespace(identifiers={("ninebot_e_scooters", identifier)})
#     assert asyncio.run(integration.async_remove_config_entry_device(hass, entry, device)) is True
#     for coroutine in scheduled:
#         asyncio.run(coroutine)
#     assert removed == (["entry-1"] if removes_entry else [])
