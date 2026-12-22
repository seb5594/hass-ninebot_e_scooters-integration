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
    E2_PRO_REGISTERS,
    VCU_REGISTERS,
)
from scooter_simulator import (
    SimulatedGattClient,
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
        assert coordinator.data.battery_health_percent == 96, "known registers are refreshed at once"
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
