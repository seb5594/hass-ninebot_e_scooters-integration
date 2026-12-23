"""Ninebot E2 Pro: chained crypto on the dashboard, ESC and battery board registers.

Register contents are the raw words read from an E2 Pro (ESC firmware 0x012B,
BLE 1.2.7) on 2026-12-19, see docs/E2_PRO_RESEARCH.md. The serial and the
session password are made up.
"""

import asyncio
import importlib
import sys
from types import ModuleType, SimpleNamespace

import pytest

from custom_components.ninebot_e_scooters.models.profiles import (
    CONFIGURABLE_MODELS,
    NINEBOT_E2_PRO,
    PROFILES_BY_NAME,
    identify_model,
)
from custom_components.ninebot_e_scooters.models.transports import transport_for_family
from custom_components.ninebot_e_scooters.protocols.data import ScooterData
from custom_components.ninebot_e_scooters.protocols.ninebot.packet import (
    CMD_READ,
    CMD_READ_ACK,
    CMD_WRITE,
    DeviceId,
    NinebotPacket,
)
from custom_components.ninebot_e_scooters.protocols.ninebot.registers import (
    CLASSIC_REGISTERS,
    E2_PRO_REGISTERS,
    VCU_REGISTERS,
    apply_packet,
)
from scooter_simulator import (
    SimulatedGattClient,
    SimulatedScooter,
    answer_quickly,
    bring_into_range,
    poll,
    words,
)
from test_runtime_import import runtime  # noqa: F401  (pytest fixture)

SERIAL = b"N2ADA2524P1234"
NAME = "E2 Pro 1234"
SAVED_PASSWORD = bytes.fromhex("ab" * 16)  # The key the runtime fixture stores.

E2_PRO_BOARDS = {
    DeviceId.ESC: {
        0x10: SERIAL,
        0x1A: words(0x012B),                          # ESC firmware
        0x1B: words(0, 0, 0x0800),                    # no error, no warning, activated
        0x22: words(79),                              # 79 %
        0x25: words(2765),                            # 27.65 km left
        0x26: words(0),                               # parked
        0x29: (121103).to_bytes(4, "little"),         # 121.103 km in total
        0x32: (0x0088355B).to_bytes(4, "little"),     # total power-on time
        0x34: (21231).to_bytes(4, "little"),          # 5.9 h riding
        0x3E: words(160),                             # 16.0 degrees
        0x47: words(3942),                            # 39.42 V
        0x65: words(0),                               # average speed, parked
        0x67: words(0x0142, 0x0127),                  # BMS 1.4.2, BLE 1.2.7
        0x75: words(1),
        0xB9: words(0),                               # trip distance, 10 m
        0xBA: words(318),                             # trip power-on time, s
    },
    DeviceId.VCU_BATTERY: {
        0x0A: words(0x32A5),                          # made 2025-05-05
        0x13: words(765),                             # 7.65 Ah designed
        0x59: words(5),                               # charge cycles
        0x5B: words(602),                             # 6.02 Ah left
        0x8D: words(4),                               # 0.04 A drawn while parked
        0x96: words(15),
        0x97: words(14),
        0xA0: words(3912, 3908, 3912, 3912, 3914, 3916, 3916, 3916, 3919, 3919),
        0xE1: (34968).to_bytes(4, "little"),          # 34.968 Ah delivered in total
        0xE3: (1258).to_bytes(4, "little"),           # 1.258 kWh delivered in total
    },
}

E2_PRO_READINGS = {
    "serial": SERIAL.decode(), "firmware_version": "V1.2.11", "bms_version": "V1.4.2",
    "ble_version": "V1.2.7", "error_flags": 0, "warning_flags": 0, "status_flags": 0x0800,
    "is_lock_on": False, "battery_percent": 79, "battery_voltage_v": 39.42, "speed_kmh": 0.0,
    "distance_left_km": 27.65, "odometer_km": 121.103, "total_runtime_s": 0x0088355B,
    "total_ridetime_s": 21231, "frame_temperature_c": 16.0, "work_mode": 1,
    "speed_average_kmh": 0.0, "trip_distance_m": 0.0, "uptime_s": 318,
    "battery_manufacture_date": "2025-05-05", "battery_designed_capacity_ah": 7.65,
    "battery_charge_cycles": 5, "battery_capacity_ah": 6.02, "battery_current_a": 0.04,
    "battery_temperature_1_c": 15, "battery_temperature_2_c": 14,
    "battery_capacity_delivered_ah": 34.968, "battery_energy_delivered_wh": 1258,
}


def e2_pro(**options) -> SimulatedScooter:
    return SimulatedScooter(NAME, SERIAL, E2_PRO_BOARDS, **options)


def test_e2_pro_transport():
    transport = transport_for_family(PROFILES_BY_NAME["Ninebot E2 Pro"].protocol)
    assert transport.handshake_boards == (DeviceId.DASHBOARD,)
    assert transport.host_id == DeviceId.PHONE
    assert transport.registers is E2_PRO_REGISTERS
    assert transport.resumes_with_password
    assert transport.refuses_link_security
    assert not any(other.refuses_link_security for family, other in
                   ((family, transport_for_family(family)) for family in ("ninebot_e", "ninebot_vcu")))


def test_e2_pro_reads_the_esc_and_the_battery_board_only():
    specs = (*E2_PRO_REGISTERS.core, *E2_PRO_REGISTERS.optional)
    assert {spec.target for spec in specs} == {DeviceId.ESC, DeviceId.VCU_BATTERY}
    assert E2_PRO_REGISTERS.session_probe.index == 0x22
    # The Bluetooth password sits at ESC 0x17.
    assert not any(spec.target == DeviceId.ESC and spec.index <= 0x17 < spec.index + spec.words
                   for spec in specs)


@pytest.mark.parametrize(("registers", "temperatures", "current"), [
    pytest.param(E2_PRO_REGISTERS, (15.0, None), 0.04, id="e2_pro"),
    pytest.param(VCU_REGISTERS, (15.0, 0.0), -0.04, id="vcu"),
])
def test_the_battery_board_is_decoded_with_the_scooter_map(registers, temperatures, current):
    data = ScooterData()
    for index in (0x96, 0x8D):
        assert apply_packet(data, NinebotPacket(DeviceId.VCU_BATTERY, DeviceId.PHONE, CMD_READ_ACK,
                                                index, words(15 if index == 0x96 else 4)), registers)
    assert (data.battery_temperature_1_c, data.battery_temperature_2_c) == temperatures
    assert data.battery_current_a == pytest.approx(current)


def test_e2_pro_names_its_ride_modes():
    assert E2_PRO_REGISTERS.work_modes == {0: "walk", 1: "drive", 2: "sport", 3: "eco"}
    assert 0x75 in {spec.index for spec in E2_PRO_REGISTERS.core}


@pytest.mark.parametrize("serial,name", [
    (None, "E2 Pro 0776"),
    (None, "E2 Pro 0776\x00\x00\x00"),
    ("N2ADA2524P0776", None),
    (b"N2ADA2524P0776\x00", "E2 Pro 0776"),
], ids=["name", "padded name", "serial", "serial and name"])
def test_e2_pro_is_recognized_by_its_name_or_serial(serial, name):
    finding = identify_model(serial, name)
    assert finding.model == "Ninebot E2 Pro"
    assert PROFILES_BY_NAME[finding.model].protocol == NINEBOT_E2_PRO
    assert "Ninebot E2 Pro" in CONFIGURABLE_MODELS


@pytest.mark.parametrize("name", ["E2 Pro", "E2 Pro 07761", "My E2 Pro 0776", "E2 0776"])
def test_other_names_do_not_claim_the_e2_pro(name):
    assert identify_model(None, name).model is None


def test_the_name_is_enough_to_set_the_e2_pro_up_automatically():
    from custom_components.ninebot_e_scooters.helpers.discovery import needs_explicit_model

    assert not needs_explicit_model("E2 Pro 0776")
    assert needs_explicit_model("NBScooter1234")


def test_first_pairing_reads_every_register_from_the_esc(runtime):  # noqa: F811
    async def check():
        scooter, _ = runtime("Ninebot E2 Pro")
        scooter._pairing_completed = False
        answer_quickly(scooter)
        simulated = e2_pro()
        await bring_into_range(scooter, SimulatedGattClient(simulated), NAME)

        data = await poll(scooter, times=1 + len(E2_PRO_REGISTERS.optional))

        assert scooter._authentication_mode == "first_pairing"
        for field, expected in E2_PRO_READINGS.items():
            assert getattr(data, field) == pytest.approx(expected), field
        assert scooter.detected_model == "Ninebot E2 Pro"
        reads = [request for request in simulated.requests if request.command == CMD_READ]
        assert {request.target for request in reads} == {DeviceId.ESC, DeviceId.VCU_BATTERY}
        assert data.battery_cell_voltages == pytest.approx(
            (3.912, 3.908, 3.912, 3.912, 3.914, 3.916, 3.916, 3.916, 3.919, 3.919))
        assert not any(request.index == 0x17 for request in reads)
        await scooter.async_shutdown()
    asyncio.run(check())


def test_the_first_poll_reads_every_register_in_blocks(runtime):  # noqa: F811
    async def check():
        scooter, _ = runtime("Ninebot E2 Pro")
        answer_quickly(scooter)
        simulated = e2_pro(stored_password=SAVED_PASSWORD)
        await bring_into_range(scooter, SimulatedGattClient(simulated), NAME)

        data = await poll(scooter)

        assert data.serial == SERIAL.decode()
        assert len(data.battery_cell_voltages) == 10
        assert data.battery_energy_delivered_wh == 1258
        reads = [request for request in simulated.requests if request.command == CMD_READ]
        assert len(reads) == len(E2_PRO_REGISTERS.core) + len(E2_PRO_REGISTERS.optional)
        await scooter.async_shutdown()
    asyncio.run(check())


def test_the_first_reads_stop_at_their_time_budget(runtime, monkeypatch):  # noqa: F811
    async def check():
        scooter, _ = runtime("Ninebot E2 Pro")
        monkeypatch.setattr(sys.modules["custom_components.ninebot_e_scooters.runtime.ninebot"],
                            "FIRST_READ_BUDGET", 0)
        answer_quickly(scooter)
        simulated = e2_pro(stored_password=SAVED_PASSWORD)
        await bring_into_range(scooter, SimulatedGattClient(simulated), NAME)

        await poll(scooter)
        first = sum(request.command == CMD_READ for request in simulated.requests)
        await poll(scooter)

        assert first == len(E2_PRO_REGISTERS.core) + 1
        assert sum(request.command == CMD_READ for request in simulated.requests) == 2 * first
        await scooter.async_shutdown()
    asyncio.run(check())


def test_stored_password_logs_in_without_the_power_button(runtime):  # noqa: F811
    async def check():
        scooter, _ = runtime("Ninebot E2 Pro")
        answer_quickly(scooter)
        simulated = e2_pro(stored_password=SAVED_PASSWORD)
        await bring_into_range(scooter, SimulatedGattClient(simulated), NAME)

        data = await poll(scooter)

        assert scooter._authentication_mode == "stored_password_login"
        assert simulated.commands()[:2] == [0x5B, 0x5D]
        assert 0x5C not in simulated.commands()
        assert data.battery_percent == 79
        assert data.battery_voltage_v == pytest.approx(39.42)
        await scooter.async_shutdown()
    asyncio.run(check())


def test_standby_keeps_the_link_until_the_esc_wakes_up(runtime):  # noqa: F811
    async def check():
        scooter, _ = runtime("Ninebot E2 Pro")
        answer_quickly(scooter)
        simulated = e2_pro(stored_password=SAVED_PASSWORD)
        for board in (DeviceId.ESC, DeviceId.VCU_BATTERY):  # Only the dashboard answers.
            simulated._boards[board]._words.clear()
        client = SimulatedGattClient(simulated)
        await bring_into_range(scooter, client, NAME)

        for _ in range(3):
            await poll(scooter)
            scooter._retry_not_before = 0  # The standby pause has passed.

        assert scooter._stage == "scooter_standby"
        assert client.is_connected
        for board in (DeviceId.ESC, DeviceId.VCU_BATTERY):
            for index, block in E2_PRO_BOARDS[board].items():
                simulated.store(board, index, block)
        data = await poll(scooter)

        assert data.battery_percent == 79
        assert simulated.commands().count(0x5B) == 1  # One login, so one beep.
        await scooter.async_shutdown()
    asyncio.run(check())


class LockingE2Pro(SimulatedScooter):
    """Sets the status word's lock bit on a 1 written to 0x70 and clears it on 0x71."""

    def _answer(self, request):
        reply = super()._answer(request)
        if request.command == CMD_WRITE and request.target == DeviceId.ESC and self._applies_writes:
            status = int.from_bytes(self._boards[DeviceId.ESC].read(0x1D, 2), "little")
            if request.index == 0x70:
                status |= 0x0002
            elif request.index == 0x71:
                status &= ~0x0002
            self.store(DeviceId.ESC, 0x1D, words(status))
        return reply


async def connected_e2_pro(runtime, **options):  # noqa: F811
    scooter, _ = runtime("Ninebot E2 Pro")
    answer_quickly(scooter)
    simulated = LockingE2Pro(NAME, SERIAL, E2_PRO_BOARDS, stored_password=SAVED_PASSWORD, **options)
    await bring_into_range(scooter, SimulatedGattClient(simulated), NAME)
    await poll(scooter)
    return scooter, simulated


def writes(simulated):
    return [(request.index, request.data) for request in simulated.requests if request.command == CMD_WRITE]


def test_e2_pro_locks_and_unlocks_at_a_standstill(runtime):  # noqa: F811
    async def check():
        scooter, simulated = await connected_e2_pro(runtime)
        assert scooter.data.is_lock_on is False
        assert scooter.setting_fresh("is_lock_on")

        await scooter.async_set_lock(True)
        assert scooter.data.is_lock_on is True
        await scooter.async_set_lock(False)

        assert scooter.data.is_lock_on is False
        assert writes(simulated) == [(0x70, words(1)), (0x71, words(1))]
        await scooter.async_shutdown()
    asyncio.run(check())


def test_e2_pro_is_never_locked_while_moving(runtime):  # noqa: F811
    async def check():
        scooter, simulated = await connected_e2_pro(runtime)
        simulated.store(DeviceId.ESC, 0x26, words(120))  # 12 km/h since the last poll

        with pytest.raises(Exception, match="moving"):
            await scooter.async_set_lock(True)

        assert writes(simulated) == []
        await scooter.async_shutdown()
    asyncio.run(check())


def test_an_unconfirmed_lock_is_reported(runtime):  # noqa: F811
    async def check():
        scooter, simulated = await connected_e2_pro(runtime, applies_writes=False)

        with pytest.raises(Exception, match="did not confirm"):
            await scooter.async_set_lock(True)

        assert scooter.data.is_lock_on is False
        await scooter.async_shutdown()
    asyncio.run(check())


def test_e2_pro_keeps_the_ride_mode_read_only():
    assert E2_PRO_REGISTERS.writable_fields == {"is_lock_on"}
    assert CLASSIC_REGISTERS.writable_fields == frozenset()


def test_a_reading_clears_the_bluez_notice(runtime, monkeypatch):  # noqa: F811
    async def check():
        scooter, _ = runtime("Ninebot E2 Pro")
        telemetry = sys.modules["custom_components.ninebot_e_scooters.runtime.telemetry"]
        cleared = []
        monkeypatch.setattr(telemetry, "clear_link_security_issue",
                            lambda hass, entry_id: cleared.append(entry_id))
        answer_quickly(scooter)
        await bring_into_range(scooter, SimulatedGattClient(e2_pro(stored_password=SAVED_PASSWORD)), NAME)

        await poll(scooter)

        assert cleared and set(cleared) == {"test"}
        await scooter.async_shutdown()
    asyncio.run(check())


def test_classic_scooters_still_probe_the_battery_board():
    assert CLASSIC_REGISTERS.session_probe.target == DeviceId.BMS


@pytest.fixture
def link_security(monkeypatch):
    created, deleted = [], []

    def module(name, **attributes):
        value = ModuleType(name)
        value.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, value)
        return value

    issues = module("homeassistant.helpers.issue_registry",
                    async_create_issue=lambda hass, domain, issue_id, **details: created.append((issue_id, details)),
                    async_delete_issue=lambda hass, domain, issue_id: deleted.append(issue_id),
                    IssueSeverity=SimpleNamespace(WARNING="warning", ERROR="error"))
    module("homeassistant", __path__=[])
    module("homeassistant.const", Platform=SimpleNamespace(SENSOR="sensor", BINARY_SENSOR="binary_sensor",
                                                           SWITCH="switch", LOCK="lock", SELECT="select"))
    module("homeassistant.core", HomeAssistant=object)
    module("homeassistant.helpers", issue_registry=issues)
    for name in ("const", "helpers.link_security"):
        monkeypatch.delitem(sys.modules, f"custom_components.ninebot_e_scooters.{name}", raising=False)
    helper = importlib.import_module("custom_components.ninebot_e_scooters.helpers.link_security")
    return helper, created, deleted


@pytest.mark.parametrize("message,bluez_path,expected", [
    ("E2 Pro 0776: Failed to connect after 1 attempt(s): failed to discover services, device disconnected",
     "/org/bluez/hci0/dev_E0_6A_14_34_00_00", True),
    ("failed to discover services, device disconnected", None, False),
    ("Failed to connect after 1 attempt(s): TimeoutError", "/org/bluez/hci0/dev_E0_6A_14_34_00_00", False),
], ids=["bluez drop", "proxy drop", "out of range"])
def test_only_a_bluez_link_that_drops_is_blamed_on_link_security(link_security, message, bluez_path, expected):
    helper, _, _ = link_security
    assert helper.is_link_security_refusal(Exception(message), bluez_path) is expected


def test_notice_is_raised_and_cleared_per_entry(link_security):
    helper, created, deleted = link_security
    helper.raise_link_security_issue(None, "entry1", "E2 Pro 0776")
    helper.clear_link_security_issue(None, "entry1")
    assert created == [("bluez_link_security_entry1", {
        "is_fixable": False, "severity": "error", "translation_key": "bluez_link_security",
        "translation_placeholders": {"name": "E2 Pro 0776"},
    })]
    assert deleted == ["bluez_link_security_entry1"]
