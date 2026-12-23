"""Ninebot word-register polling on the shared authenticated GATT session."""

from __future__ import annotations

import asyncio
from collections import Counter

from ..protocols.ninebot.packet import (
    CMD_READ,
    CMD_READ_ACK,
    NinebotPacket,
    make_read,
)
from ..protocols.ninebot.registers import (
    BYTES_PER_WORD,
    CLASSIC_REGISTERS,
    RegisterMap,
    RegisterSpec,
)
from .constants import KNOWN_STATIC_READ_DELAY, ONCE_PER_SESSION

OPTIONAL_READ_INTERVAL = 60
UNANSWERED_READ_INTERVAL = 300
# Optional registers never read yet are fetched together, within this many
# seconds per poll, so a new or restarted entry fills its entities at once.
FIRST_READ_BUDGET = 8.0
# Unanswered reads in a row that tell a silent board from an unknown register.
READS_UNTIL_SILENT = 2


class BoardWatch:
    """Notice boards that are asleep or missing, because every silent read costs a full timeout.

    A silent board is asked once per poll, which is enough to see it wake up. A board
    that answers anything at all is read in full, whatever registers it may lack.
    """

    def __init__(self) -> None:
        self._asked: set[int] = set()
        self._answered: set[int] = set()
        self._misses: Counter[int] = Counter()

    def start_poll(self) -> None:
        """Give every board a new chance; the silent ones keep their record."""
        for board in self._answered:
            del self._misses[board]
        self._asked.clear()
        self._answered.clear()

    def note(self, board: int, *, answered: bool) -> None:
        """Record the outcome of one read."""
        self._asked.add(board)
        if answered:
            self._answered.add(board)
        else:
            self._misses[board] += 1

    def may_answer(self, board: int) -> bool:
        """Tell whether another read in this poll is worth its timeout."""
        return (board in self._answered or board not in self._asked
                or self._misses[board] < READS_UNTIL_SILENT)


class NinebotMixin:
    """Poll confirmed read-only tables without reusing Xiaomi block offsets."""

    @property
    def _register_map(self) -> RegisterMap:
        """The register layout of the selected family; classic unless it says otherwise."""
        transport = getattr(self, "transport_profile", None)
        return getattr(transport, "registers", None) or CLASSIC_REGISTERS

    async def _async_read_ninebot_block(self, spec: RegisterSpec) -> NinebotPacket | None:
        """Read adjacent words; discard an incomplete block atomically."""
        if self._register_map.reads_whole_blocks:
            requests = ((spec.index, spec.words * BYTES_PER_WORD),)
        else:
            requests = tuple((spec.index + offset, BYTES_PER_WORD) for offset in range(spec.words))
        parts = []
        for index, length in requests:
            reply = await self._async_crypto_request(
                make_read(spec.target, index, length),
                expected_commands={CMD_READ, CMD_READ_ACK},
                timeout=1.2, accept_timeout=True, quiet_timeout=True,
            )
            self._boards.note(spec.target, answered=reply is not None)
            if reply is None or len(reply.data) != length:
                return None
            parts.append(reply.data)
        return NinebotPacket(spec.target, self._host_id, CMD_READ_ACK, spec.index, b"".join(parts))

    async def _async_read_ninebot_registers(self) -> list[NinebotPacket]:
        """Read core values and at most one optional block per cycle."""
        registers = self._register_map
        self._last_protocol = registers.protocol_label
        self._boards.start_poll()
        replies = []
        if self._initial_telemetry is not None:
            replies.append(self._initial_telemetry)
            self._boards.note(self._initial_telemetry.source, answered=True)
            self._initial_telemetry = None
        initial_addresses = {(packet.source, packet.index) for packet in replies}
        for spec in registers.core:
            if (spec.target, spec.index) in initial_addresses or not self._boards.may_answer(spec.target):
                continue
            response = await self._async_read_ninebot_block(spec)
            if response is not None:
                replies.append(response)
        if not replies:
            return replies
        loop = asyncio.get_running_loop()
        now = loop.time()
        self._let_known_registers_wait(now)
        if untried := [spec for spec in registers.optional
                       if _optional_key(spec) not in self._next_setting_read_at]:
            deadline = now + FIRST_READ_BUDGET
            for spec in untried:
                if _optional_key(spec) in self._next_setting_read_at:
                    continue  # Postponed with the rest of a silent board.
                await self._async_read_optional(spec, now, replies)
                if loop.time() >= deadline:
                    break
            return replies
        for _ in registers.optional:
            spec = registers.optional[self._ninebot_optional_index % len(registers.optional)]
            self._ninebot_optional_index += 1
            if now < self._next_setting_read_at.get(_optional_key(spec), 0):
                continue
            if await self._async_read_optional(spec, now, replies):
                break
        return replies

    def _let_known_registers_wait(self, now: float) -> None:
        """Spend the first poll of a session on values that may have changed since the last one."""
        for spec in self._register_map.optional:
            if spec.static and self._is_known(spec.fields[0]):
                self._next_setting_read_at.setdefault(_optional_key(spec), now + KNOWN_STATIC_READ_DELAY)

    async def _async_read_optional(
        self, spec: RegisterSpec, now: float, replies: list[NinebotPacket]
    ) -> bool:
        """Read one optional block; True if a request went out."""
        key = _optional_key(spec)
        is_settled = spec.static and self._is_known(spec.fields[0])
        self._next_setting_read_at[key] = ONCE_PER_SESSION if is_settled else now + OPTIONAL_READ_INTERVAL
        ask = self._boards.may_answer(spec.target)
        response = await self._async_read_ninebot_block(spec) if ask else None
        if response is not None:
            replies.append(response)
            self._unanswered_until.pop(key, None)
        else:
            self._postpone_unanswered(spec, now + UNANSWERED_READ_INTERVAL)
        return ask

    def _postpone_unanswered(self, spec: RegisterSpec, until: float) -> None:
        """Leave an unknown register alone for a while, or all of them on a silent board."""
        board_is_silent = not self._boards.may_answer(spec.target)
        for other in self._register_map.optional:
            if other is spec or (board_is_silent and other.target == spec.target):
                key = _optional_key(other)
                self._next_setting_read_at[key] = self._unanswered_until[key] = until


def _optional_key(spec: RegisterSpec) -> str:
    """Board and register, as they appear in the diagnostics."""
    return f"0x{int(spec.target):02X}/0x{spec.index:02X}"
