"""A connected scooter inside a genuine Home Assistant.

The other end of the link is the simulated scooter of the regular suite; the
state machine, the update coordinator and the storage are the real ones.
"""

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.const import CONF_ADDRESS, EVENT_STATE_CHANGED  # noqa: E402
from homeassistant.core import callback  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.ninebot_e_scooters.const import (  # noqa: E402
    CONF_MODEL,
    CONF_POLL_INTERVAL,
    DOMAIN,
)
from custom_components.ninebot_e_scooters.protocols.ninebot.packet import DeviceId  # noqa: E402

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
    DeviceId.ESC: {0x1D: words(0), 0x25: words(2350), 0x29: (120123).to_bytes(4, "little")},
    DeviceId.BMS: {0x31: words(7650, 80, 12, 4120), 0x35: bytes((45, 46))},
}


@pytest.fixture
async def live_scooter(hass):
    """A Max G2 that answered its first polls; the link double comes along."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, title=NAME,
        data={CONF_ADDRESS: ADDRESS, "bluetooth_name": NAME, "app_key": PASSWORD, "paired": True},
        options={CONF_MODEL: "Ninebot Max G2", CONF_POLL_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    scooter = SimulatedScooter(NAME, b"01GXE2319C0338", PARKED_MAX_G2,
                               stored_password=bytes.fromhex(PASSWORD))
    client = SimulatedGattClient(scooter)
    answer_quickly(entry.runtime_data)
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
