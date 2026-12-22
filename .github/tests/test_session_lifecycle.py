"""What happens to the link and the readings when Home Assistant stops, unloads or restarts."""

import asyncio
import sys

import pytest

from scooter_simulator import (
    SimulatedGattClient,
    SimulatedScooter,
    answer_quickly,
    bring_into_range,
    poll,
    words,
)
from test_runtime_import import runtime  # noqa: F401  (fixture)

NAME = "NBScooter1234"
SAVED_PASSWORD = bytes.fromhex("ab" * 16)  # The key the runtime fixture stores.


async def polled_scooter(runtime):  # noqa: F811
    """A coordinator with a live session that has read the battery once."""
    coordinator, _updates = runtime("Ninebot Max G2")
    answer_quickly(coordinator)
    simulated = SimulatedScooter(NAME, b"01GXE2319C0338", {0x22: {0x32: words(80)}},
                                 stored_password=SAVED_PASSWORD)
    client = SimulatedGattClient(simulated)
    await bring_into_range(coordinator, client, NAME)
    await poll(coordinator)
    return coordinator, simulated, client


def test_shutdown_interrupts_a_waiting_request_and_lets_it_finish(runtime):  # noqa: F811
    async def check():
        coordinator, _simulated, client = await polled_scooter(runtime)
        async with coordinator._command_lock:
            shutdown = asyncio.create_task(coordinator.async_shutdown())
            await asyncio.sleep(0)
            assert coordinator._packet_queue.get_nowait() is None
            assert client.is_connected
        await shutdown
        assert not client.is_connected
    asyncio.run(check())


def test_home_assistant_may_shut_the_coordinator_down_twice(runtime):  # noqa: F811
    async def check():
        coordinator, _simulated, _client = await polled_scooter(runtime)
        store = coordinator._telemetry_store
        await coordinator.async_shutdown()
        assert store.saved["values"]["battery_percent"] == 80
        store.saved = None
        await coordinator.async_shutdown()
        assert store.saved is None
    asyncio.run(check())


def test_a_pending_write_takes_the_newest_reading(runtime):  # noqa: F811
    async def check():
        coordinator, simulated, _client = await polled_scooter(runtime)
        requested = coordinator._telemetry_store.pending
        simulated.store(0x22, 0x32, words(79))
        await poll(coordinator)
        assert coordinator._telemetry_store.pending is requested, "asking again postpones the write"
        assert requested()["values"]["battery_percent"] == 79

        coordinator._telemetry_store.pending = None
        await poll(coordinator)
        assert coordinator._telemetry_store.pending is not None
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_restored_readings_are_not_written_back(runtime):  # noqa: F811
    async def check():
        coordinator, _simulated, _client = await polled_scooter(runtime)
        payload = coordinator._readings_to_save()
        await coordinator.async_shutdown()

        restarted, _updates = runtime("Ninebot Max G2")

        async def load():
            return payload

        restarted._telemetry_store.async_load = load
        restarted._feedback_invitation._store.async_load = load
        await restarted.async_restore_saved_data()
        assert restarted.data.battery_percent == 80
        await restarted.async_shutdown()
        assert restarted._telemetry_store.saved is None
    asyncio.run(check())


@pytest.fixture
def bluez(runtime, monkeypatch):  # noqa: F811
    """BlueZ as bleak-retry-connector shows it, with one link nobody owns any more."""
    connection = sys.modules["custom_components.ninebot_e_scooters.runtime.connection"]
    links = {"AA:BB:CC:DD:EE:FF": object()}

    async def get_device(address):
        return links.get(address)

    async def close_stale_connections(device):
        links.update({address: None for address, link in links.items() if link is device})

    monkeypatch.setattr(connection, "get_device", get_device)
    monkeypatch.setattr(connection, "close_stale_connections", close_stale_connections)
    return connection, links


def test_a_link_from_an_earlier_run_is_closed(runtime, bluez):  # noqa: F811
    async def check():
        _connection, links = bluez
        coordinator, _updates = runtime("Ninebot Max G2")
        await coordinator.async_close_stale_link()
        assert links == {coordinator.address: None}
        await coordinator.async_close_stale_link()
    asyncio.run(check())


@pytest.mark.parametrize("trouble", ["hangs", BrokenPipeError(), EOFError()], ids=str)
def test_a_troubled_bluez_does_not_stop_the_search(runtime, bluez, monkeypatch, trouble):  # noqa: F811
    async def check():
        connection, _links = bluez

        async def get_device(_address):
            if trouble == "hangs":
                await asyncio.sleep(60)
            raise trouble

        monkeypatch.setattr(connection, "get_device", get_device)
        monkeypatch.setattr(connection, "STALE_LINK_TIMEOUT", 0.01)
        coordinator, _updates = runtime("Ninebot Max G2")
        await coordinator.async_close_stale_link()
        assert not coordinator._command_lock.locked()
    asyncio.run(check())
