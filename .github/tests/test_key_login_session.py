"""The coordinator and a Xiaomi scooter that asks for its owner's key.

The real coordinator talks to the simulated scooter over a simulated Bluetooth client.
Nothing waits for real minutes: `let_time_pass` moves the coordinator's clocks instead.
"""

import asyncio
from datetime import timedelta
import sys

import pytest

from custom_components.ninebot_e_scooters.protocols.data import ScooterData
from custom_components.ninebot_e_scooters.protocols.miot.properties import KEY_LOGIN_PROPERTIES
from key_login_simulator import (
    LOGIN_KEY,
    PARKED_READINGS,
    PARKED_SCOOTER,
    Garage,
    KeyLoginScooter,
    answer_quickly,
)
from scooter_simulator import poll
from test_runtime_import import runtime  # noqa: F401  (pytest fixture)

ULTRA = "Xiaomi Electric Scooter 4 Ultra"
MODELS = (ULTRA, "Xiaomi Electric Scooter 4 Pro (2nd Gen)", "Xiaomi Electric Scooter 5",
          "Xiaomi Electric Scooter 5 Pro", "Xiaomi Electric Scooter 5 Max")
ENTRY_DATA = {"login_key": LOGIN_KEY.hex(), "paired": True}
CORE = [tuple(spec.address) for spec in KEY_LOGIN_PROPERTIES.core]


class TestedGarage(Garage):
    """Also counts how often Home Assistant is told to ask for another key."""

    __test__ = False

    def __init__(self, coordinator, scooter) -> None:
        super().__init__(coordinator, scooter)
        self.reauthentications = 0
        coordinator.entry.async_start_reauth = self._ask_for_key

    def _ask_for_key(self, _hass) -> None:
        self.reauthentications += 1

    async def visit(self) -> ScooterData:
        """One refresh that starts with a fresh advertisement."""
        assert self.advertise()
        return await poll(self.coordinator)

    async def visit_after(self, seconds: float) -> ScooterData:
        self.let_time_pass(seconds)
        return await self.visit()


@pytest.fixture
def garage(runtime, monkeypatch):  # noqa: F811
    """Build a garage; its scooter stands in Bluetooth range."""
    answer_quickly(monkeypatch)

    def build(scooter=None, model=ULTRA, name="dreame.scooter.p2301", data=ENTRY_DATA) -> TestedGarage:
        coordinator, updates = runtime(model, name, data)
        garage = TestedGarage(coordinator, scooter or KeyLoginScooter())
        garage.updates = updates
        connection = sys.modules["custom_components.ninebot_e_scooters.runtime.connection"]
        monkeypatch.setattr(connection, "establish_connection", garage.connect)
        return garage

    return build


@pytest.mark.parametrize("model", MODELS)
def test_the_first_visit_reads_everything_without_any_pairing(garage, model):
    async def check():
        parked = garage(model=model)
        data = await parked.visit()

        assert {name: getattr(data, name) for name in PARKED_READINGS} == PARKED_READINGS
        assert parked.coordinator._authentication_mode == "xiaomi_account_key"
        assert len(parked.scooter.requests) == 3, "all nineteen values with three requests"
        assert parked.scooter.logins == 1 and parked.reauthentications == 0
        assert parked.updates == [], "no pairing key is made up for these scooters"
        await parked.coordinator.async_shutdown()
        assert not parked.clients[0].is_connected
    asyncio.run(check())


def test_the_link_is_held_while_readings_move_and_released_when_they_stand_still(garage):
    async def check():
        charging = garage()
        coordinator = charging.coordinator
        await charging.visit()
        for voltage in range(4700, 4710):
            charging.let_time_pass(59)
            charging.scooter.ride(voltage=float(voltage), current=-170.0, charging=True)
            data = await poll(coordinator)
        assert (data.battery_voltage_v, data.battery_current_a, data.is_charging) == (47.09, -1.7, True)
        assert len(charging.clients) == 1 and charging.clients[0].is_connected

        charging.let_time_pass(59)
        await poll(coordinator)
        assert charging.clients[0].is_connected, "two equal readings prove nothing yet"
        charging.let_time_pass(1)
        await poll(coordinator)
        assert not charging.clients[0].is_connected, "the owner can open Mi Home again"
        assert coordinator.scooter_reachable and not coordinator.telemetry_stale
        assert not charging.advertise(), "the next visit is due in five minutes"

        charging.let_time_pass(300)
        await charging.visit()
        assert len(charging.clients) == 2 and charging.scooter.logins == 2
        assert not charging.clients[1].is_connected, "still nothing moved"
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_scooter_that_stands_still_costs_little(garage):
    """Values that can change are read on every visit, versions once a day."""
    async def check():
        parked = garage()
        await parked.visit()
        parked.let_time_pass(60)
        await poll(parked.coordinator)
        static = {tuple(spec.address) for spec in KEY_LOGIN_PROPERTIES.optional if spec.static}

        for _ in range(3):
            parked.let_time_pass(300)
            parked.scooter.requests.clear()
            await parked.visit()
            asked = {address for request in parked.scooter.requests for address in request}
            assert len(parked.scooter.requests) == 2
            assert set(CORE) <= asked and not static & asked

        parked.scooter.module_version = b"2.5.3_0041"
        assert (await parked.visit_after(300)).ble_version == "2.5.3_0037"
        parked.scooter.requests.clear()
        assert (await parked.visit_after(24 * 3600)).ble_version == "2.5.3_0041"
        assert static <= {address for request in parked.scooter.requests for address in request}
        await parked.coordinator.async_shutdown()
    asyncio.run(check())


def test_a_poll_in_between_asks_for_the_core_values_only(garage):
    async def check():
        parked = garage()
        await parked.visit()
        parked.scooter.requests.clear()
        await poll(parked.coordinator)
        assert parked.scooter.requests == [CORE]
        await parked.coordinator.async_shutdown()
    asyncio.run(check())


def test_a_switched_off_scooter_is_no_live_reading(garage):
    """It answers with the values from the moment it was switched off, for days."""
    async def check():
        parked = garage(KeyLoginScooter(properties={**PARKED_SCOOTER, (3, 10): (0, True)}))
        coordinator = parked.coordinator
        await parked.visit()
        read_at = coordinator._last_telemetry_at
        await parked.coordinator._async_disconnect()

        parked.let_time_pass(660)
        await parked.visit()
        assert coordinator._last_telemetry_at == read_at - timedelta(seconds=660)
        assert coordinator.scooter_reachable, "it is in range"
        assert coordinator.telemetry_stale and not coordinator.telemetry_cache_valid

        parked.let_time_pass(300)
        parked.scooter.ride(percent=80)
        await parked.visit()
        assert not coordinator.telemetry_stale and parked.clients[-1].is_connected
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_readings_kept_over_a_restart_do_not_count_as_live(garage):
    async def check():
        parked = garage()
        await parked.visit()
        saved, read_at = parked.coordinator.data, parked.coordinator._last_telemetry_at
        await parked.coordinator.async_shutdown()

        restarted = garage()
        restarted.coordinator.data = saved
        restarted.coordinator._last_telemetry_at = read_at
        await restarted.visit()
        assert not restarted.clients[0].is_connected, "one visit was enough"
        assert restarted.coordinator._last_telemetry_at == read_at
        await restarted.coordinator.async_shutdown()
    asyncio.run(check())


def test_a_scooter_that_leaves_is_noticed(garage):
    async def check():
        parked = garage()
        coordinator = parked.coordinator
        await parked.visit()
        parked.clients[0].lose_connection()
        assert not coordinator.scooter_reachable and coordinator._miot_link is None
        await asyncio.sleep(0.01)  # The cleanup runs in the background.

        parked.let_time_pass(5)
        await parked.visit()
        parked.let_time_pass(60)
        await poll(coordinator)
        assert coordinator.scooter_reachable
        parked.let_time_pass(420)
        assert not coordinator.scooter_reachable, "it missed a visit"
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_lost_connection_ends_the_running_read_at_once(garage, monkeypatch):
    from custom_components.ninebot_e_scooters.protocols.miot import link
    monkeypatch.setattr(link, "READ_TIMEOUT", 60)

    async def check():
        parked = garage()
        coordinator = parked.coordinator
        await parked.visit()
        parked.scooter.ignored_requests = 1
        reading = asyncio.create_task(coordinator._async_update_data())
        while not parked.scooter.requests[3:]:
            await asyncio.sleep(0.001)
        parked.clients[0].lose_connection()
        with pytest.raises(Exception, match="connection was closed"):
            await asyncio.wait_for(reading, 1)
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_wrong_key_is_tried_twice_and_then_asked_for(garage):
    async def check():
        parked = garage(KeyLoginScooter(login_key=bytes(32)))
        coordinator = parked.coordinator
        coordinator.data = ScooterData(battery_percent=54)
        with pytest.raises(Exception, match="refused the login"):
            await parked.visit()
        assert parked.reauthentications == 0, "a scooter that wakes up may refuse the right key"

        parked.let_time_pass(60)
        with pytest.raises(Exception, match="refused the login"):
            await parked.visit()
        assert parked.reauthentications == 1

        parked.let_time_pass(24 * 3600)
        assert not parked.advertise(), "the same key would only be refused again"
        assert (await poll(coordinator)).battery_percent == 54
        assert parked.scooter.refusals == 2 and parked.reauthentications == 1
        assert not any(client.is_connected for client in parked.clients)
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_single_refusal_is_forgiven(garage):
    async def check():
        parked = garage()
        for _ in range(3):
            parked.scooter.login_key = bytes(32)
            with pytest.raises(Exception, match="refused the login"):
                await parked.visit()
            parked.let_time_pass(300)
            parked.scooter.login_key = LOGIN_KEY
            await parked.visit()
            await parked.coordinator._async_disconnect()
            parked.let_time_pass(300)
        assert parked.scooter.refusals == 3 and parked.reauthentications == 0
        await parked.coordinator.async_shutdown()
    asyncio.run(check())


def test_without_a_key_nobody_bothers_the_scooter(garage):
    """The owner may have picked this model for a scooter that was set up as another one."""
    async def check():
        parked = garage(data={"app_key": "ab" * 16, "paired": True})
        with pytest.raises(Exception, match="key from the owner's Xiaomi account is missing"):
            await parked.visit()
        assert parked.clients == [] and parked.reauthentications == 1
        assert not parked.advertise()
        await parked.coordinator.async_shutdown()
    asyncio.run(check())


def test_a_scooter_that_just_woke_up_is_tried_again(garage):
    """For about half a minute after it is switched on it logs in but answers no request."""
    async def check():
        parked = garage()
        parked.scooter.ignored_requests = 2
        with pytest.raises(Exception, match="did not answer"):
            await parked.visit()
        assert not parked.clients[0].is_connected
        assert 0 < parked.coordinator._retry_not_before - asyncio.get_running_loop().time() <= 15

        parked.let_time_pass(15)
        assert (await parked.visit()).battery_percent == 54
        await parked.coordinator.async_shutdown()
    asyncio.run(check())


def test_properties_the_scooter_lacks_are_left_alone_for_an_hour(garage):
    """The plain Scooter 5 knows none of the values of the fourth service."""
    async def check():
        without_service = {address: value for address, value in PARKED_SCOOTER.items() if address[0] != 4}
        parked = garage(KeyLoginScooter(properties=without_service))
        data = await parked.visit()
        assert data.serial is None and data.firmware_version is None and data.battery_percent == 54
        assert parked.coordinator.diagnostics["properties"]["4.4"] == {"status": "0xF05D"}

        for minutes, is_asked in ((59, False), (1, True)):
            parked.let_time_pass(minutes * 60)
            parked.scooter.requests.clear()
            await poll(parked.coordinator)
            assert any(address[0] == 4 for request in parked.scooter.requests
                       for address in request) is is_asked
            parked.coordinator._readings_moved_at = asyncio.get_running_loop().time()
            if not parked.clients[-1].is_connected:
                parked.let_time_pass(300)
                assert parked.advertise()
        await parked.coordinator.async_shutdown()
    asyncio.run(check())
