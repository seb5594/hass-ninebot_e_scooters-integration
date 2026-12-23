"""A connected scooter inside a genuine Home Assistant.

The other end of the link is the simulated scooter of the regular suite; the
state machine, the update coordinator and the storage are the real ones.
"""

from datetime import timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.const import (  # noqa: E402
    CONF_ADDRESS,
    EVENT_HOMEASSISTANT_STOP,
    EVENT_STATE_CHANGED,
)
from homeassistant.core import callback  # noqa: E402
from homeassistant.helpers import device_registry  # noqa: E402
from homeassistant.helpers.storage import Store  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.common import (  # noqa: E402
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ninebot_e_scooters.const import (  # noqa: E402
    CONF_MODEL,
    CONF_POLL_INTERVAL,
    DOMAIN,
)
from custom_components.ninebot_e_scooters.helpers.storage import storage_key  # noqa: E402
from custom_components.ninebot_e_scooters.models.profiles import AUTO_MODEL  # noqa: E402
from custom_components.ninebot_e_scooters.protocols.ninebot.packet import DeviceId  # noqa: E402
from custom_components.ninebot_e_scooters.protocols.ninebot.registers import CLASSIC_REGISTERS  # noqa: E402
from custom_components.ninebot_e_scooters.runtime import connection, ninebot  # noqa: E402
from custom_components.ninebot_e_scooters.runtime.constants import TELEMETRY_SAVE_DELAY  # noqa: E402

from scooter_simulator import (  # noqa: E402
    SimulatedGattClient,
    SimulatedScooter,
    answer_quickly,
    bring_into_range,
    words,
)

ADDRESS = "AA:BB:CC:DD:EE:01"
NAME = "NBScooter1234"
PASSWORD = "ab" * 16
PARKED_MAX_G2 = {
    DeviceId.ESC: {0x1A: words(0x0128), 0x1D: words(0), 0x25: words(2350), 0x29: (120123).to_bytes(4, "little")},
    DeviceId.BMS: {0x31: words(7650, 80, 12, 4120), 0x35: bytes((45, 46))},
}


def add_scooter(hass, model="Ninebot Max G2") -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, title=NAME,
        data={CONF_ADDRESS: ADDRESS, "bluetooth_name": NAME, "app_key": PASSWORD, "paired": True},
        options={CONF_MODEL: model, CONF_POLL_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def live_scooter(hass, hass_storage, request):
    """A Max G2 that answered its first polls; the link double comes along."""
    entry = add_scooter(hass, *getattr(request, "param", ()))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    scooter = SimulatedScooter(NAME, b"01GXE2319C0338", PARKED_MAX_G2,
                               stored_password=bytes.fromhex(PASSWORD))
    client = SimulatedGattClient(scooter)
    answer_quickly(entry.runtime_data)
    async with entry.runtime_data._command_lock:
        pass  # Setup may still be looking for a link left open by an earlier run.
    await bring_into_range(entry.runtime_data, client, NAME)
    for _ in range(2):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert entry.runtime_data.last_update_success
    return entry, client


async def test_a_parked_scooter_adds_nothing_to_the_recorder(hass, live_scooter):
    """Polling used to change an attribute of every sensor, each one a new database row."""
    entry, _client = live_scooter
    battery = hass.states.get("sensor.nbscooter1234_battery")
    assert battery.state == "80" and battery.attributes["value_is_cached"] is False

    changed = []

    @callback
    def note_change(event):
        changed.append(event.data["entity_id"])

    hass.bus.async_listen(EVENT_STATE_CHANGED, note_change)
    for _ in range(5):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert changed == []


@pytest.mark.parametrize("live_scooter", [(AUTO_MODEL,)], indirect=True)
async def test_the_device_page_names_the_recognised_model(hass, live_scooter):
    """The serial number gives the model away as soon as the scooter answers."""
    entry, _client = live_scooter
    (device,) = device_registry.async_entries_for_config_entry(device_registry.async_get(hass), entry.entry_id)
    assert (device.manufacturer, device.model) == ("Segway-Ninebot", "Ninebot Max G2")
    assert entry.options[CONF_MODEL] == "Ninebot Max G2"


async def test_the_device_page_follows_a_firmware_update(hass, live_scooter, monkeypatch):
    """Home Assistant takes the version over from the entities, but only when it adds them."""
    entry, client = live_scooter
    coordinator, scooter = entry.runtime_data, client.scooter

    def shown_version():
        registry = device_registry.async_get(hass)
        (device,) = device_registry.async_entries_for_config_entry(registry, entry.entry_id)
        return device.sw_version

    assert shown_version() == "V1.2.8"
    scooter.store(DeviceId.ESC, 0x1A, words(0x0129))
    await coordinator._async_disconnect()
    scooter.accept_new_link()
    monkeypatch.setattr(ninebot, "KNOWN_STATIC_READ_DELAY", 0)
    await bring_into_range(coordinator, SimulatedGattClient(scooter), NAME)
    for _ in CLASSIC_REGISTERS.optional:
        await coordinator.async_refresh()
    assert shown_version() == "V1.2.9"


async def test_readings_are_written_once_in_a_while(hass, hass_storage, live_scooter):
    """One write per save delay, however often the scooter is polled in between."""
    entry, _client = live_scooter
    started = dt_util.utcnow()
    for minutes in (1, 5, 10):
        async_fire_time_changed(hass, started + timedelta(minutes=minutes))
        await hass.async_block_till_done()
        await entry.runtime_data.async_refresh()
    assert storage_key(ADDRESS) not in hass_storage

    newest_reading = entry.runtime_data._last_telemetry_at.isoformat()
    async_fire_time_changed(hass, started + timedelta(seconds=TELEMETRY_SAVE_DELAY + 1))
    await hass.async_block_till_done()
    saved = hass_storage[storage_key(ADDRESS)]["data"]
    assert saved["values"]["battery_percent"] == 80
    assert saved["last_read_at"] >= newest_reading


async def test_unloading_saves_once_and_ends_the_polling(hass, hass_storage, live_scooter):
    """Home Assistant shuts a coordinator down on its own after the entry did."""
    entry, client = live_scooter
    coordinator = entry.runtime_data
    with patch.object(Store, "async_save", autospec=True, side_effect=Store.async_save) as save:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
    assert [call.args[0].key for call in save.call_args_list] == [storage_key(ADDRESS)]
    assert hass_storage[storage_key(ADDRESS)]["data"]["values"]["battery_percent"] == 80
    assert not client.is_connected
    assert getattr(coordinator, "_shutdown_requested", True)  # Home Assistant 2023.5+


async def test_stopping_home_assistant_releases_the_scooter(hass, hass_storage, live_scooter):
    """BlueZ would keep the link open, and a connected scooter does not advertise."""
    _entry, client = live_scooter
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert not client.is_connected
    assert hass_storage[storage_key(ADDRESS)]["data"]["values"]["battery_percent"] == 80


async def test_a_link_left_behind_is_closed_before_the_first_scan(hass, hass_storage, bluetooth_api):
    forgotten = object()
    order = Mock()
    order.attach_mock(getattr(bluetooth_api, "async_request_active_scan", Mock()), "scan")
    with patch.object(connection, "get_device", AsyncMock(return_value=forgotten)), \
            patch.object(connection, "close_stale_connections", AsyncMock()) as close:
        order.attach_mock(close, "close")
        assert await hass.config_entries.async_setup(add_scooter(hass).entry_id)
        await hass.async_block_till_done()
    assert order.mock_calls[0].args == (forgotten,)
    assert close.await_count == 1
