"""The integration inside a genuine Home Assistant: flows, entities, options, unload.

They need Home Assistant and pytest-homeassistant-custom-component. The shared
engine installs both for every release the Compatibility workflow lists; to run them
locally: python .engine/.scripts/ha_matrix.py run 2026.9.4
"""

from copy import copy
import inspect
from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries  # noqa: E402
from homeassistant.components import bluetooth  # noqa: E402
from homeassistant.config_entries import ConfigEntryState  # noqa: E402
from homeassistant.const import CONF_ADDRESS, MAJOR_VERSION, MINOR_VERSION  # noqa: E402
from homeassistant.exceptions import HomeAssistantError  # noqa: E402
from homeassistant.helpers import device_registry, entity_registry  # noqa: E402
from homeassistant.helpers.translation import async_get_translations  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.ninebot_e_scooters import (  # noqa: E402
    async_remove_config_entry_device,
    diagnostics,
)
from custom_components.ninebot_e_scooters.helpers import compat  # noqa: E402
from custom_components.ninebot_e_scooters.const import (  # noqa: E402
    CONF_MODEL,
    CONF_PAIRING_PASSWORD,
    CONF_POLL_INTERVAL,
    DOMAIN,
)
from custom_components.ninebot_e_scooters.helpers.sensor_groups import CONF_SENSOR_GROUPS  # noqa: E402

from real_scooter import ADDRESS, NAME  # noqa: E402

HA_VERSION = (MAJOR_VERSION, MINOR_VERSION)
CALLBACK_FEATURES = ("scan_interval", "scan_duration", "replay")


@pytest.fixture
def entry(hass):
    """A paired scooter that was set up before."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ADDRESS,
        title=NAME,
        data={CONF_ADDRESS: ADDRESS, "bluetooth_name": NAME, "app_key": "ab" * 16, "paired": True},
        options={CONF_MODEL: "Mi Electric Scooter 1S", CONF_POLL_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    return entry


async def test_user_flow_lists_the_scooter_and_creates_the_entry(hass):
    with patch(f"custom_components.{DOMAIN}.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert result["type"] == "form" and result["step_id"] == "user"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ADDRESS: ADDRESS})
        if result["type"] == "progress":
            # Releases that support async_show_progress's progress_task poll
            # the pairing attempt themselves; older ones already awaited it
            # inline and returned create_entry directly above.
            await hass.async_block_till_done()
            result = await hass.config_entries.flow.async_configure(result["flow_id"])
        await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert result["title"] == NAME
    assert result["data"][CONF_ADDRESS] == ADDRESS
    assert result["data"]["paired"] is False  # No BLEDevice in this fixture; see runtime/flow_pairing.py.
    assert result["options"][CONF_SENSOR_GROUPS] == []


async def test_options_flow_receives_the_entry_on_every_release(hass, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form" and result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_POLL_INTERVAL: 30, CONF_MODEL: "Mi Electric Scooter 1S"})
    assert result["type"] == "create_entry"
    assert entry.options[CONF_POLL_INTERVAL] == 30


async def test_pairing_password_from_the_options_replaces_the_stored_key(hass, entry):
    settings = {CONF_POLL_INTERVAL: 10, CONF_MODEL: "Mi Electric Scooter 1S"}
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**settings, CONF_PAIRING_PASSWORD: "not a password"})
    assert result["type"] == "form"
    assert result["errors"] == {CONF_PAIRING_PASSWORD: "invalid_pairing_password"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**settings, CONF_PAIRING_PASSWORD: "00112233 44556677 8899aabb ccddeeff"})
    assert result["type"] == "create_entry"
    assert entry.data["app_key"] == "00112233445566778899aabbccddeeff"
    assert entry.data["paired"] is True
    assert CONF_PAIRING_PASSWORD not in entry.options


OTHER_ADDRESS, OTHER_NAME = "AA:BB:CC:DD:EE:01", "NBScooter4321"


async def reconfigure(hass, entry, **answers):
    """Open the reconfigure form of the entry and submit it."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    assert result["type"] == "form" and result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], answers)
    await hass.async_block_till_done()
    return result


@pytest.mark.skipif(HA_VERSION < (2024, 4), reason="reconfigure flows arrived in 2024.4")
async def test_reconfiguring_hands_the_entry_over_to_another_scooter(
        hass, entry, scooter_advertisement, caplog):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    scooter_advertisement.address, scooter_advertisement.name = OTHER_ADDRESS, OTHER_NAME

    with patch.object(hass.config_entries, "async_reload", wraps=hass.config_entries.async_reload) as reload:
        result = await reconfigure(
            hass, entry, **{CONF_ADDRESS: OTHER_ADDRESS, CONF_MODEL: "Ninebot Max G2"})

    assert result["type"] == "abort" and result["reason"] == "reconfigured"
    assert entry.state is ConfigEntryState.LOADED
    assert reload.call_count == 1
    assert "has an update listener" not in caplog.text, "Home Assistant asks users to report that"

    assert entry.data[CONF_ADDRESS] == entry.runtime_data.address == OTHER_ADDRESS
    assert (entry.title, entry.data["bluetooth_name"]) == (OTHER_NAME, OTHER_NAME)
    assert entry.data["paired"] is False
    assert entry.data["app_key"] != "ab" * 16, "the password belongs to the other scooter"
    assert entry.options[CONF_MODEL] == "Ninebot Max G2"
    assert entry.options[CONF_POLL_INTERVAL] == 10
    # Otherwise the new scooter is discovered again and the old one never.
    assert entry.unique_id == OTHER_ADDRESS
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.skipif(HA_VERSION < (2024, 4), reason="reconfigure flows arrived in 2024.4")
async def test_reconfiguring_asks_for_what_the_scooter_name_does_not_tell(
        hass, entry, scooter_advertisement):
    scooter_advertisement.address, scooter_advertisement.name = OTHER_ADDRESS, OTHER_NAME
    result = await reconfigure(
        hass, entry, **{CONF_ADDRESS: OTHER_ADDRESS, CONF_PAIRING_PASSWORD: "not a password"})
    assert result["errors"] == {
        CONF_MODEL: "model_required", CONF_PAIRING_PASSWORD: "invalid_pairing_password"}
    assert entry.data[CONF_ADDRESS] == ADDRESS

    hass.config_entries.async_update_entry(entry, title="My scooter")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {
        CONF_ADDRESS: OTHER_ADDRESS, CONF_MODEL: "Ninebot Max G2",
        CONF_PAIRING_PASSWORD: "00112233445566778899aabbccddeeff"})
    assert result["reason"] == "reconfigured"
    assert (entry.data["app_key"], entry.data["paired"]) == ("00112233445566778899aabbccddeeff", True)
    assert entry.title == "My scooter", "a name the user chose is kept"


@pytest.mark.skipif(HA_VERSION < (2024, 4), reason="reconfigure flows arrived in 2024.4")
async def test_a_scooter_with_the_same_password_is_still_another_scooter(
        hass, entry, scooter_advertisement):
    """Somebody may have entered the password of the old integration for both of them."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    scooter_advertisement.address = OTHER_ADDRESS
    await reconfigure(hass, entry, **{
        CONF_ADDRESS: OTHER_ADDRESS, CONF_MODEL: entry.options[CONF_MODEL],
        CONF_PAIRING_PASSWORD: entry.data["app_key"]})
    assert entry.runtime_data.address == OTHER_ADDRESS


async def test_a_rejected_form_keeps_the_chosen_scooter(hass, bluetooth_api, scooter_advertisement):
    """The browser selects the first scooter of the list if the form does not name one."""
    second = copy(scooter_advertisement)
    second.address = OTHER_ADDRESS
    bluetooth_api.async_discovered_service_info.return_value = [scooter_advertisement, second]
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ADDRESS: OTHER_ADDRESS, CONF_PAIRING_PASSWORD: "not a password"})
    assert result["errors"] == {CONF_PAIRING_PASSWORD: "invalid_pairing_password"}
    (address,) = (field for field in result["data_schema"].schema if field == CONF_ADDRESS)
    assert address.default() == OTHER_ADDRESS


async def test_the_entry_of_a_replaced_scooter_gets_the_id_of_its_new_one(hass, entry):
    """Earlier releases left the ID of the first scooter behind when reconfiguring."""
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_ADDRESS: OTHER_ADDRESS})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.unique_id == OTHER_ADDRESS


async def test_an_id_that_belongs_to_another_entry_stays_there(hass, entry):
    MockConfigEntry(domain=DOMAIN, unique_id=OTHER_ADDRESS, source="ignore").add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_ADDRESS: OTHER_ADDRESS})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.unique_id == ADDRESS


@pytest.mark.skipif(HA_VERSION < (2024, 4), reason="reconfigure flows arrived in 2024.4")
async def test_only_the_device_of_a_replaced_scooter_can_be_deleted(
        hass, entry, scooter_advertisement):
    async def may_be_deleted(address):
        registry = device_registry.async_get(hass)
        (device,) = (device for device in device_registry.async_entries_for_config_entry(registry, entry.entry_id)
                     if (DOMAIN, address) in device.identifiers)
        return await async_remove_config_entry_device(hass, entry, device)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not await may_be_deleted(ADDRESS), "the scooter goes together with its entry"

    scooter_advertisement.address, scooter_advertisement.name = OTHER_ADDRESS, OTHER_NAME
    await reconfigure(hass, entry, **{CONF_ADDRESS: OTHER_ADDRESS, CONF_MODEL: "Ninebot Max G2"})
    assert await may_be_deleted(ADDRESS)
    assert not await may_be_deleted(OTHER_ADDRESS)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_setup_serves_assets_registers_for_advertisements_and_names_entities(
        hass, entry, http, bluetooth_api, frontend_modules):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    served = ("/api/ninebot_e_scooters/power_button.gif", "/api/ninebot_e_scooters/pairing_dialog.js")
    if hasattr(http, "async_register_static_paths"):
        registered = [config.url_path for config in http.async_register_static_paths.call_args.args[0]]
    else:
        registered = [call.args[0] for call in http.register_static_path.call_args_list]
    assert tuple(registered) == served
    frontend_modules.assert_called_once()

    options = bluetooth_api.async_register_callback.call_args.kwargs
    parameters = inspect.signature(bluetooth.async_register_callback).parameters
    for feature in CALLBACK_FEATURES:
        assert (feature in options) == (feature in parameters), feature
    if hasattr(bluetooth, "BluetoothCallbackReplay"):
        assert options["replay"] is bluetooth.BluetoothCallbackReplay.NEWEST_FIRST
    if hasattr(bluetooth, "async_clear_advertisement_history"):
        bluetooth_api.async_clear_advertisement_history.assert_called_with(hass, ADDRESS)

    registry = entity_registry.async_get(hass)
    entities = entity_registry.async_entries_for_config_entry(registry, entry.entry_id)
    assert {item.domain for item in entities} == {"sensor", "binary_sensor", "switch", "lock", "select"}
    # Disabled-by-default entities have no state, but the registry keeps their name.
    names = {item.entity_id: item.original_name for item in entities}
    assert all(names.values()), names
    assert len({(item.domain, item.original_name) for item in entities}) == len(entities)
    assert hass.states.get("sensor.miscooter5977_battery").name == f"{NAME} Battery"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_optional_sensor_groups_appear_and_disappear_with_the_options(hass, entry):
    registry = entity_registry.async_get(hass)

    def provided_keys():
        return {
            item.unique_id.removeprefix(f"{ADDRESS}_")
            for item in entity_registry.async_entries_for_config_entry(registry, entry.entry_id)
        }

    async def choose_sensor_groups(groups):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        await hass.config_entries.options.async_configure(result["flow_id"], {
            CONF_POLL_INTERVAL: 10, CONF_MODEL: "Mi Electric Scooter 1S", CONF_SENSOR_GROUPS: groups,
        })
        await hass.async_block_till_done()

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    parked = provided_keys()
    assert {"battery_percent", "odometer", "connected"} <= parked
    assert not parked & {"speed", "battery_temperature_1", "firmware_version", "error_flags"}
    assert not parked & {"problem", "telemetry_stale", "last_telemetry", "detected_model"}

    await choose_sensor_groups(["riding", "temperatures"])
    assert {"speed", "trip_distance", "battery_temperature_1"} <= provided_keys()

    await choose_sensor_groups([])
    assert provided_keys() == parked

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_diagnostics_redact_through_the_release_specific_helper(hass, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entry.runtime_data._last_error = f"{NAME} - {ADDRESS}: Failed to connect after 4 attempt(s)"
    report = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    assert "Failed to connect after 4 attempt(s)" in report["coordinator"]["last_error"]
    for private in (ADDRESS, NAME, "ab" * 16):
        assert private not in str(report)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_refused_command_is_explained_in_the_language_of_the_user(hass, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(HomeAssistantError) as refused:
        await entry.runtime_data.async_set_tail_light(True)
    assert str(refused.value) == "The scooter has not reported the current setting yet. Try again in a moment."
    if HA_VERSION >= (2023, 12):
        error = refused.value
        german = await async_get_translations(hass, "de", "exceptions", {error.translation_domain})
        assert german[f"component.{DOMAIN}.exceptions.{error.translation_key}.message"].startswith(
            "Der Scooter hat die aktuelle Einstellung noch nicht gemeldet.")


async def test_background_tasks_start_lazily_and_belong_to_the_entry(hass, entry):
    order = []

    async def work():
        order.append("task")
        return "done"

    task = compat.create_background_task(entry, hass, work(), "ninebot_test")
    order.append("scheduled")
    assert await task == "done"
    assert order == ["scheduled", "task"]
