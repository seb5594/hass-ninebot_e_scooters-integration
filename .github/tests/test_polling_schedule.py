"""What a poll costs, above all when some of the scooter does not answer.

Every unanswered read waits for its full timeout and keeps the lock button and
the next poll waiting with it, so silence has to be noticed early and remembered.
"""

import asyncio
from collections import Counter
import logging
import sys

import pytest

from custom_components.ninebot_e_scooters.protocols.ninebot.packet import CMD_READ, DeviceId
from custom_components.ninebot_e_scooters.protocols.ninebot.registers import (
    CLASSIC_REGISTERS,
    E2_PRO_REGISTERS,
    VCU_REGISTERS,
)
from scooter_simulator import (
    SimulatedGattClient,
    SimulatedM365,
    SimulatedScooter,
    answer_quickly,
    bring_into_range,
    poll,
    words,
)
from test_e2_pro import E2_PRO_BOARDS
from test_model_families import classic_ninebot_boards, xiaomi_boards
from test_runtime_import import runtime  # noqa: F401  (fixture)
from test_vcu_generation import F3_BOARDS

SAVED_PASSWORD = bytes.fromhex("ab" * 16)  # The key the runtime fixture stores.
SERIAL = b"01GXE2319C0338"
NAME = "NBScooter1234"
XIAOMI_SERIALS = {
    "Mi Electric Scooter 1S": b"25700/00012345",
    "Mi Electric Scooter Pro": b"18832/00012345",
    "Mi Electric Scooter": b"13678/00012345",
}
M365_CORE_REGISTERS = {0xB0, 0x31}
M365_STATIC = {0x10, 0x20}  # Serial number with the firmware version, date of manufacture.
M365_CHANGING = {"Mi Electric Scooter Pro": {0x3B}, "Mi Electric Scooter": {0x3B, 0x75}}
# Optional registers missing in the register file of classic_ninebot_boards().
UNKNOWN_TO_THIS_MAX_G2 = {
    (DeviceId.ESC, 0x32), (DeviceId.ESC, 0x34), (DeviceId.BMS, 0x18), (DeviceId.BMS, 0x1C)}


async def connect(runtime, model, boards, **options):  # noqa: F811
    coordinator, _updates = runtime(model)
    answer_quickly(coordinator, reply_timeout=0.02)
    simulated = SimulatedScooter(NAME, SERIAL, boards, stored_password=SAVED_PASSWORD, **options)
    await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)
    return coordinator, simulated


async def reads_of_the_next_poll(coordinator, simulated) -> list[tuple[int, int]]:
    """Board and register of every read the scooter gets in one poll."""
    simulated.requests.clear()
    coordinator._retry_not_before = 0  # A standby pause has passed.
    await poll(coordinator)
    return [(request.target, request.index) for request in simulated.requests
            if request.command == CMD_READ]


def without(boards: dict, *missing: tuple[int, int]) -> dict:
    """The same scooter with some registers it does not know."""
    return {board: {index: block for index, block in blocks.items() if (board, index) not in missing}
            for board, blocks in boards.items()}


def test_a_sleeping_scooter_is_only_knocked_at(runtime):  # noqa: F811
    async def check():
        coordinator, simulated = await connect(runtime, "Ninebot E2 Pro", E2_PRO_BOARDS)
        await poll(coordinator)
        for board in E2_PRO_BOARDS:
            simulated._boards[board]._words.clear()

        falls_asleep = await reads_of_the_next_poll(coordinator, simulated)
        assert Counter(board for board, _index in falls_asleep) == {
            DeviceId.ESC: 2, DeviceId.VCU_BATTERY: 1}
        for _ in range(3):
            assert await reads_of_the_next_poll(coordinator, simulated) == [
                (DeviceId.ESC, 0x22), (DeviceId.VCU_BATTERY, 0x8D)]
        assert coordinator._stage == "scooter_standby"

        for board, blocks in E2_PRO_BOARDS.items():
            for index, block in blocks.items():
                simulated.store(board, index, block)
        wakes_up = await reads_of_the_next_poll(coordinator, simulated)
        assert wakes_up[:len(E2_PRO_REGISTERS.core)] == [
            (spec.target, spec.index) for spec in E2_PRO_REGISTERS.core]
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_board_that_lacks_one_register_is_still_read(runtime):  # noqa: F811
    """Only complete silence counts; a missing register says nothing about its neighbours."""
    async def check():
        boards = without(E2_PRO_BOARDS, (DeviceId.ESC, 0x1D), (DeviceId.ESC, 0x47), (DeviceId.ESC, 0x26))
        coordinator, simulated = await connect(runtime, "Ninebot E2 Pro", boards)
        for _ in range(3):
            asked = await reads_of_the_next_poll(coordinator, simulated)
            assert {(spec.target, spec.index) for spec in E2_PRO_REGISTERS.core} <= set(asked)
        assert (coordinator.data.battery_percent, coordinator.data.work_mode) == (79, 1)
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_missing_battery_board_is_noticed_after_two_reads(runtime):  # noqa: F811
    async def check():
        coordinator, simulated = await connect(
            runtime, "Ninebot Max G3", {DeviceId.VCU: F3_BOARDS[DeviceId.VCU]},
            handshake_board=DeviceId.VCU_BLUETOOTH)
        first = await reads_of_the_next_poll(coordinator, simulated)
        assert sum(board == DeviceId.VCU_BATTERY for board, _index in first) == 2
        assert coordinator.data.frame_temperature_c == pytest.approx(21.5)

        for _ in range(len(VCU_REGISTERS.optional)):
            later = await reads_of_the_next_poll(coordinator, simulated)
            assert DeviceId.VCU_BATTERY not in {board for board, _index in later}
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_unknown_registers_are_not_asked_for_again_after_a_reconnect(runtime):  # noqa: F811
    async def check():
        coordinator, simulated = await connect(runtime, "Ninebot Max G2", classic_ninebot_boards(SERIAL))
        assert UNKNOWN_TO_THIS_MAX_G2 <= set(await reads_of_the_next_poll(coordinator, simulated))
        assert coordinator.diagnostics["unanswered_registers"] == ["0x20/0x32", "0x20/0x34", "0x22/0x18", "0x22/0x1C"]

        await coordinator._async_disconnect()
        simulated.accept_new_link()
        simulated.store(DeviceId.BMS, 0x3B, words(96))
        await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)
        asked = set(await reads_of_the_next_poll(coordinator, simulated))

        assert not UNKNOWN_TO_THIS_MAX_G2 & asked
        assert coordinator.data.battery_health_percent == 96, "what can change is refreshed at once"
        static = {(spec.target, spec.index) for spec in CLASSIC_REGISTERS.optional if spec.static}
        assert not static & asked, "versions wait until the link has proven stable"
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_an_unanswered_register_gets_another_chance(runtime, monkeypatch):  # noqa: F811
    """The scooter may just have been starting up."""
    async def check():
        module = sys.modules["custom_components.ninebot_e_scooters.runtime.ninebot"]
        monkeypatch.setattr(module, "UNANSWERED_READ_INTERVAL", 0)
        coordinator, simulated = await connect(runtime, "Ninebot Max G2", classic_ninebot_boards(SERIAL))
        await poll(coordinator)
        assert coordinator.data.battery_charge_count is None

        simulated.store(DeviceId.BMS, 0x1C, words(61))
        await poll(coordinator, times=len(UNKNOWN_TO_THIS_MAX_G2))  # One of them per poll.
        assert coordinator.data.battery_charge_count == 61
        assert "0x22/0x1C" not in coordinator.diagnostics["unanswered_registers"]
        await coordinator.async_shutdown()
    asyncio.run(check())


def test_a_value_nobody_can_read_is_reported_once(runtime, caplog):  # noqa: F811
    """A replacement battery without a date of manufacture used to add a line every two minutes."""
    async def check():
        coordinator, _updates = runtime("Mi Electric Scooter")
        simulated = talkative_scooter("Mi Electric Scooter")
        simulated.store(DeviceId.BMS, 0x20, bytes(6))
        await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)
        asked = await reads_within_five_minutes(coordinator, simulated)
        assert asked[DeviceId.BMS, 0x20] > 1
        await coordinator.async_shutdown()
    asyncio.run(check())
    warnings = [record.getMessage() for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(warnings) == 1 and "register 0x20 replied with 6 bytes" in warnings[0]


def talkative_scooter(model: str) -> SimulatedScooter | SimulatedM365:
    """A scooter that knows every register its model is asked for."""
    if model.startswith("Ninebot"):
        return SimulatedScooter(NAME, SERIAL, classic_ninebot_boards(SERIAL), stored_password=SAVED_PASSWORD)
    serial = XIAOMI_SERIALS[model]
    boards = xiaomi_boards()
    boards[DeviceId.ESC].update({
        0x10: serial, 0x17: bytes(6), 0x1A: words(0x0128),
        0x1B: words(0, 0, 0), 0x3A: bytes(10),        # no error, no warning, status, no trip yet
        0x68: words(0x0133),                          # Bluetooth firmware 1.3.3
        0x75: words(0), 0x7B: words(0, 0, 0),         # ride mode, then recuperation, cruise and tail light
    })
    boards[DeviceId.BMS].update({
        0x17: words(0x0115), 0x1B: words(42),         # BMS firmware 1.1.5, charge cycles
        0x20: words(0x2B11, 0, 0), 0x30: words(1),    # made on 2021-08-17
        0x3B: words(97), 0x40: words(*[3980] * 14),   # 97 % health, 3.98 V per cell
        0x67: words(0x0115),
    })
    boards[DeviceId.DASHBOARD] = {0x68: words(0x0133)}
    if model == "Mi Electric Scooter":
        return SimulatedM365(boards)
    return SimulatedScooter(NAME, serial, boards, read_reply_command=CMD_READ, answers_before_login=True)


async def reads_within_five_minutes(coordinator, simulated) -> Counter:
    """How often the scooter is asked for each register at the default poll interval."""
    asked = Counter()
    for _ in range(5 * 60 // coordinator.poll_interval):
        asked.update(await reads_of_the_next_poll(coordinator, simulated))
        for name in coordinator._next_setting_read_at:
            coordinator._next_setting_read_at[name] -= coordinator.poll_interval
    return asked


@pytest.mark.parametrize("model,version_register", [
    ("Ninebot Max G2", 0x1A),
    ("Mi Electric Scooter 1S", 0x10),
    ("Mi Electric Scooter Pro", 0x10),
    ("Mi Electric Scooter", 0x10),
])
def test_an_update_shows_up_after_the_next_connection(runtime, model, version_register):  # noqa: F811
    """Versions used to stay what they were on the day the scooter was set up."""
    async def check():
        coordinator, _updates = runtime(model)
        answer_quickly(coordinator, reply_timeout=0.02)
        simulated = talkative_scooter(model)
        for version, shown_version, health in ((0x0128, "V1.2.8", 97), (0x0129, "V1.2.9", 95)):
            simulated.store(DeviceId.ESC, 0x1A, words(version))
            simulated.store(DeviceId.BMS, 0x3B, words(health))
            simulated.accept_new_link()
            await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)

            asked = await reads_within_five_minutes(coordinator, simulated)
            assert coordinator.data.firmware_version == shown_version
            assert coordinator.data.battery_health_percent == health
            await coordinator._async_disconnect()
        assert asked[DeviceId.ESC, version_register] == 1, "once per connection is enough"
        assert asked[DeviceId.BMS, 0x3B] > 1, "the battery ages while the scooter is connected"
        await coordinator.async_shutdown()
    asyncio.run(check())


@pytest.mark.parametrize("model,register,field,late_answer,shown", [
    ("Ninebot Max G2", 0x17, "bms_version", words(0x0136), "V1.3.6"),
    ("Mi Electric Scooter Pro", 0x20, "battery_manufacture_date", words(0x2B11, 0, 0), "2021-08-17"),
    ("Mi Electric Scooter", 0x20, "battery_manufacture_date", words(0x2B11, 0, 0), "2021-08-17"),
])
def test_an_empty_answer_is_not_the_last_word(runtime, model, register, field, late_answer, shown):  # noqa: F811
    """Right after switching on, the battery may not have told the scooter anything yet."""
    async def check():
        coordinator, _updates = runtime(model)
        answer_quickly(coordinator, reply_timeout=0.02)
        simulated = talkative_scooter(model)
        simulated.store(DeviceId.BMS, register, bytes(len(late_answer)))
        await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)
        await poll(coordinator, times=4)
        assert getattr(coordinator.data, field) is None

        simulated.store(DeviceId.BMS, register, late_answer)
        await reads_within_five_minutes(coordinator, simulated)
        assert getattr(coordinator.data, field) == shown
        await coordinator.async_shutdown()
    asyncio.run(check())


@pytest.mark.parametrize("model", ["Mi Electric Scooter Pro", "Mi Electric Scooter"])
def test_an_m365_costs_one_optional_read_per_poll(runtime, model):  # noqa: F811
    """What it told before a restart is known; its versions wait until the link has proven stable."""
    async def check():
        coordinator, _updates = runtime(model)
        answer_quickly(coordinator, reply_timeout=0.02)
        simulated = talkative_scooter(model)
        for already_known in (False, True):
            simulated.accept_new_link()
            await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)
            optional = []
            for _ in range(4):
                asked = await reads_of_the_next_poll(coordinator, simulated)
                optional.append([index for _board, index in asked if index not in M365_CORE_REGISTERS])
            assert all(len(registers) <= 1 for registers in optional)
            asked = {index for registers in optional for index in registers}
            assert asked == M365_CHANGING[model] | (set() if already_known else M365_STATIC)
            await coordinator._async_disconnect()
        await coordinator.async_shutdown()
    asyncio.run(check())


@pytest.mark.parametrize("model,serial,boards,options", [
    ("Ninebot Max G2", SERIAL, classic_ninebot_boards(SERIAL), {}),
    ("Mi Electric Scooter Pro 2", b"26354/00012345", xiaomi_boards(), {"read_reply_command": CMD_READ}),
])
def test_a_poll_leaves_no_trace_in_an_info_log(runtime, caplog, model, serial, boards, options):  # noqa: F811
    """At `default: info` a line per frame adds up to more than a hundred thousand a day."""
    async def check():
        coordinator, _updates = runtime(model)
        answer_quickly(coordinator, reply_timeout=0.02)
        simulated = SimulatedScooter(NAME, serial, boards, stored_password=SAVED_PASSWORD,
                                     answers_before_login=True, **options)
        await bring_into_range(coordinator, SimulatedGattClient(simulated), NAME)
        await poll(coordinator)

        caplog.set_level(logging.INFO)
        caplog.clear()
        await poll(coordinator, times=3)
        assert [record.getMessage() for record in caplog.records] == []
        await coordinator.async_shutdown()
    asyncio.run(check())
