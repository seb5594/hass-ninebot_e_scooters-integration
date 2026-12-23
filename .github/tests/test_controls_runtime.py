"""Drive the Xiaomi 1S controls through the real coordinator and a simulated scooter.

Every write needs a fresh standstill reading and is only reported once the
scooter reads the new value back.
"""

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from custom_components.ninebot_e_scooters.protocols.ninebot.packet import (
    CMD_WRITE,
    CMD_WRITE_NO_REPLY,
    DeviceId,
    Xiaomi1sEscRegister,
)
from custom_components.ninebot_e_scooters.protocols.xiaomi import ScooterData
from custom_components.ninebot_e_scooters.helpers.utilities import UTC
from scooter_simulator import SimulatedGattClient, SimulatedScooter, answer_quickly, words
from test_runtime_import import runtime  # noqa: F401  (fixture)

PACKAGE = Path(__file__).parents[2] / "custom_components/ninebot_e_scooters"
NAME = "MIScooter1234"
SERIAL = b"25700/12345678"
PARKED = bytes(32)
RIDING = PARKED[:10] + (1500).to_bytes(2, "little", signed=True) + PARKED[12:]
SETTINGS = {
    Xiaomi1sEscRegister.WORK_MODE: words(0),
    Xiaomi1sEscRegister.SUPPLEMENTARY_KERS: words(0, 0, 0),
    Xiaomi1sEscRegister.CRUISE: words(0),
    Xiaomi1sEscRegister.TAIL_LIGHT: words(0),
}


async def parked_scooter(runtime, *, applies_writes=True, model="Mi Electric Scooter 1S"):  # noqa: F811
    """A 1S in an authenticated session with a reading taken this session."""
    coordinator, _updates = runtime(model)
    coordinator.device_name = NAME
    scooter = SimulatedScooter(NAME, SERIAL, {DeviceId.ESC: {0xB0: PARKED, **SETTINGS}},
                               host_id=coordinator._host_id, read_reply_command=1,
                               answers_before_login=True, applies_writes=applies_writes)
    client = SimulatedGattClient(scooter)

    async def establish(_device):
        return client

    coordinator._async_establish_client = establish
    info = SimpleNamespace(address=coordinator.address, name=NAME, connectable=True,
                           device=SimpleNamespace(name=NAME), source="test", rssi=-45)
    assert coordinator.async_on_live_advertisement(info)
    await coordinator._async_ensure_session()
    answer_quickly(coordinator)
    now = datetime.now(UTC)
    coordinator._control_session_started_at = now - timedelta(seconds=1)
    coordinator._last_speed_at = now
    coordinator.data = ScooterData(speed_kmh=0.0, is_tail_light_on=False, is_cruise_on=False,
                                   kers_mode=0, work_mode=0, is_lock_on=False)
    return coordinator, scooter


def run(runtime, scenario, **options):  # noqa: F811
    """Run one scenario on one event loop, from the session to its shutdown."""
    async def main():
        coordinator, scooter = await parked_scooter(runtime, **options)
        try:
            await scenario(coordinator, scooter)
        finally:
            await coordinator.async_shutdown()
    asyncio.run(main())


def connection_error():
    """The error class of the runtime the fixture loaded against its HA doubles."""
    return sys.modules["custom_components.ninebot_e_scooters.runtime.errors"].ScooterConnectionError


def test_every_refusal_is_translated(runtime):  # noqa: F811
    runtime("Mi Electric Scooter 1S")
    english = sys.modules["custom_components.ninebot_e_scooters.runtime.errors"].CONTROL_ERRORS

    def translated(path):
        return {key: text["message"] for key, text in json.loads(path.read_text())["exceptions"].items()}

    assert translated(PACKAGE / "strings.json") == translated(PACKAGE / "translations/en.json") == english
    for path in PACKAGE.glob("translations/*.json"):
        if path.stem != "en":
            texts = translated(path)
            assert list(texts) == list(english), path.name
            assert not set(texts.values()) & set(english.values()), path.name


def writes(scooter):
    return [(request.command, request.index, request.data) for request in scooter.requests
            if request.command in (CMD_WRITE, CMD_WRITE_NO_REPLY)]


@pytest.mark.parametrize(("action", "value", "field", "register", "written"), [
    pytest.param("async_set_tail_light", True, "is_tail_light_on", Xiaomi1sEscRegister.TAIL_LIGHT, 2, id="tail-light"),
    pytest.param("async_set_cruise", True, "is_cruise_on", Xiaomi1sEscRegister.CRUISE, 1, id="cruise"),
    pytest.param("async_set_kers_mode", 2, "kers_mode", Xiaomi1sEscRegister.SUPPLEMENTARY_KERS, 2, id="kers"),
    pytest.param("async_set_ride_mode", 2, "work_mode", Xiaomi1sEscRegister.WORK_MODE, 2, id="ride-mode"),
])
def test_a_stationary_write_is_confirmed_by_reading_it_back(runtime, action, value, field, register, written):  # noqa: F811
    async def scenario(coordinator, scooter):
        await getattr(coordinator, action)(value)
        assert writes(scooter) == [(CMD_WRITE_NO_REPLY, register, words(written))]
        assert getattr(coordinator.data, field) == value
        assert coordinator.setting_fresh(field)
    run(runtime, scenario)


@pytest.mark.parametrize(("action", "value"), [
    pytest.param("async_set_tail_light", False, id="tail-light"),
    pytest.param("async_set_cruise", False, id="cruise"),
    pytest.param("async_set_kers_mode", 0, id="kers"),
    pytest.param("async_set_ride_mode", 0, id="ride-mode"),
])
def test_a_setting_already_in_place_is_not_written(runtime, action, value):  # noqa: F811
    async def scenario(coordinator, scooter):
        await getattr(coordinator, action)(value)
        assert writes(scooter) == []
    run(runtime, scenario)


def test_a_moving_scooter_is_never_written(runtime):  # noqa: F811
    async def scenario(coordinator, scooter):
        scooter.store(DeviceId.ESC, 0xB0, RIDING)
        with pytest.raises(connection_error(), match="moving"):
            await coordinator.async_set_tail_light(True)
        assert writes(scooter) == []
    run(runtime, scenario)


def test_an_unconfirmed_ride_mode_is_tried_once_more_with_an_acknowledged_write(runtime):  # noqa: F811
    async def scenario(coordinator, scooter):
        with pytest.raises(connection_error(), match="did not confirm"):
            await coordinator.async_set_ride_mode(1)
        assert [command for command, _index, _data in writes(scooter)] == [CMD_WRITE_NO_REPLY, CMD_WRITE]
        assert coordinator.data.work_mode == 0
    run(runtime, scenario, applies_writes=False)


def test_an_unconfirmed_tail_light_is_reported_and_not_repeated(runtime):  # noqa: F811
    async def scenario(coordinator, scooter):
        with pytest.raises(connection_error(), match="did not confirm"):
            await coordinator.async_set_tail_light(True)
        assert len(writes(scooter)) == 1
    run(runtime, scenario, applies_writes=False)


@pytest.mark.parametrize("change", [
    pytest.param({"_last_speed_at": None}, id="no-reading-this-session"),
    pytest.param({"_session_ready": False}, id="no-session"),
    pytest.param({"last_update_success": False}, id="failed-poll"),
])
def test_controls_need_a_fresh_session(runtime, change):  # noqa: F811
    async def scenario(coordinator, scooter):
        for name, value in change.items():
            setattr(coordinator, name, value)
        assert not coordinator.control_ready
        with pytest.raises(connection_error(), match="connected, switched on and standing still"):
            await coordinator.async_set_cruise(True)
        assert writes(scooter) == []
    run(runtime, scenario)


@pytest.mark.parametrize(("action", "value", "data", "message"), [
    pytest.param("async_set_kers_mode", 3, {}, "0, 1 or 2", id="kers-out-of-range"),
    pytest.param("async_set_ride_mode", 5, {}, "Drive", id="ride-mode-out-of-range"),
    pytest.param("async_set_kers_mode", 1, {"kers_mode": None}, "not reported", id="kers-unknown"),
    pytest.param("async_set_ride_mode", 1, {"work_mode": None}, "not reported", id="ride-mode-unknown"),
    pytest.param("async_set_cruise", True, {"is_cruise_on": None}, "not reported", id="cruise-unknown"),
    pytest.param("async_set_tail_light", True, {"is_tail_light_on": None}, "not reported", id="tail-light-unknown"),
    pytest.param("async_set_lock", True, {"is_lock_on": None}, "not reported", id="lock-unknown"),
])
def test_invalid_or_unknown_settings_are_refused(runtime, action, value, data, message):  # noqa: F811
    async def scenario(coordinator, scooter):
        coordinator.data = replace(coordinator.data, **data)
        with pytest.raises(connection_error(), match=message):
            await getattr(coordinator, action)(value)
        assert writes(scooter) == []
    run(runtime, scenario)


@pytest.mark.parametrize("action, value", [
    ("async_set_lock", True), ("async_set_cruise", True), ("async_set_tail_light", True),
    ("async_set_kers_mode", 1), ("async_set_ride_mode", 1),
])
def test_read_only_families_refuse_every_control(runtime, action, value):  # noqa: F811
    coordinator, _updates = runtime("Ninebot F40")
    coordinator.data = ScooterData(speed_kmh=0.0)
    with pytest.raises(connection_error(), match="not been verified"):
        asyncio.run(getattr(coordinator, action)(value))
