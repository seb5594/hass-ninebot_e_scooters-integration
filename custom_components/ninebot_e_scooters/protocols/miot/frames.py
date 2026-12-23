"""Packets of the Xiaomi Bluetooth service and the MIoT property requests inside them.

Both sides split a message into numbered fragments and acknowledge what they received.
A packet starts with a little-endian number: fragments count from 1, and 0 announces one
of these control packets:

    00 00 | 00 | channel | fragments u16      a message in this many fragments follows
    00 00 | 01 | status  | number u16 ...     acknowledgement, or fragments to repeat
    00 00 | 02 | channel | message            a message short enough for one packet
    00 00 | 03 | 00                           acknowledgement of such a message
    00 00 | 04 | kind | packets | size        limits the scooter proposes
    00 00 | 05 | kind | packets | size        the same limits, accepted

Adapted from adrisg/ha-scooter (MIT, see docs/THIRD_PARTY.md).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import IntEnum
import struct
from typing import NamedTuple

NUMBER_LENGTH = 2
CONTROL_PACKET = b"\x00\x00"


class PacketKind(IntEnum):
    """Third byte of a control packet."""

    ANNOUNCEMENT = 0x00
    ACKNOWLEDGEMENT = 0x01
    SINGLE_MESSAGE = 0x02
    SINGLE_MESSAGE_ACKNOWLEDGEMENT = 0x03
    LIMITS = 0x04
    LIMITS_ACCEPTED = 0x05


class TransferStatus(IntEnum):
    """What the receiver of a fragmented message reports back."""

    COMPLETE = 0x00
    READY = 0x01
    REPEAT = 0x05


class Channel(IntEnum):
    """Purpose of a message, named in its announcement."""

    PROPERTIES = 0x00
    PUBLIC_POINT = 0x03
    LOGIN_PROOF = 0x05


@dataclass(frozen=True, slots=True)
class Fragment:
    """One numbered part of an announced message."""

    number: int
    data: bytes

    def build(self) -> bytes:
        """The packet that carries this fragment."""
        return self.number.to_bytes(NUMBER_LENGTH, "little") + self.data


@dataclass(frozen=True, slots=True)
class Announcement:
    """A message in this many fragments is about to follow."""

    channel: int
    fragments: int

    def build(self) -> bytes:
        """The packet that announces a message to the scooter."""
        return CONTROL_PACKET + struct.pack(
            "<BBH", PacketKind.ANNOUNCEMENT, self.channel, self.fragments)


@dataclass(frozen=True, slots=True)
class Acknowledgement:
    """The other side's view of a transfer; `repeat` numbers the fragments it lacks."""

    status: int
    repeat: tuple[int, ...] = ()

    def build(self) -> bytes:
        """The packet that reports this status to the scooter."""
        return CONTROL_PACKET + bytes((PacketKind.ACKNOWLEDGEMENT, self.status))


@dataclass(frozen=True, slots=True)
class SingleMessage:
    """A complete message in one packet."""

    data: bytes


@dataclass(frozen=True, slots=True)
class Limits:
    """The transfer limits the scooter proposes; the host confirms them unchanged."""

    kind: int
    packets: int
    packet_size: int

    @property
    def fragment_size(self) -> int:
        """Bytes of a message that fit next to the fragment number."""
        return self.packet_size - NUMBER_LENGTH

    def accept(self) -> bytes:
        """The packet that confirms the limits."""
        return CONTROL_PACKET + bytes(
            (PacketKind.LIMITS_ACCEPTED, self.kind, self.packets, self.packet_size))


Packet = Fragment | Announcement | Acknowledgement | SingleMessage | Limits

READY = Acknowledgement(TransferStatus.READY).build()
COMPLETE = Acknowledgement(TransferStatus.COMPLETE).build()
SINGLE_MESSAGE_RECEIVED = CONTROL_PACKET + bytes((PacketKind.SINGLE_MESSAGE_ACKNOWLEDGEMENT, 0))


def parse_packet(raw: bytes) -> Packet | None:
    """Recognize one notification; None for anything incomplete or unknown."""
    if len(raw) <= NUMBER_LENGTH:
        return None
    number, body = int.from_bytes(raw[:NUMBER_LENGTH], "little"), raw[NUMBER_LENGTH:]
    if number:
        return Fragment(number, body)
    kind, content = body[0], body[1:]
    if kind == PacketKind.ACKNOWLEDGEMENT and content:
        return Acknowledgement(content[0], _numbers(content[1:]))
    if kind == PacketKind.ANNOUNCEMENT and len(content) >= 3:
        return Announcement(content[0], int.from_bytes(content[1:3], "little"))
    if kind == PacketKind.SINGLE_MESSAGE and content:
        return SingleMessage(content[1:])
    if kind == PacketKind.LIMITS and len(content) >= 3:
        return Limits(content[0], content[1], content[2])
    return None


def _numbers(raw: bytes) -> tuple[int, ...]:
    return tuple(int.from_bytes(raw[offset:offset + NUMBER_LENGTH], "little")
                 for offset in range(0, len(raw) - 1, NUMBER_LENGTH))


def split_message(message: bytes, fragment_size: int) -> tuple[Fragment, ...]:
    """Cut a message into fragments of at most `fragment_size` bytes."""
    return tuple(
        Fragment(number, message[offset:offset + fragment_size])
        for number, offset in enumerate(range(0, len(message), fragment_size), start=1)
    )


class IncomingMessage:
    """Collect the fragments of one announced message."""

    def __init__(self, announcement: Announcement) -> None:
        self._expected = announcement.fragments
        self._parts: dict[int, bytes] = {}

    def add(self, fragment: Fragment) -> bytes | None:
        """Return the whole message once its last missing fragment arrived."""
        self._parts[fragment.number] = fragment.data
        if len(self._parts) < self._expected:
            return None
        return b"".join(self._parts[number] for number in sorted(self._parts))


class PropertyId(NamedTuple):
    """Address of a MIoT property: the service it belongs to and its number there."""

    service: int
    number: int

    def __str__(self) -> str:
        """The notation of the MIoT specification, for example 1.2."""
        return f"{self.service}.{self.number}"


class ValueType(IntEnum):
    """Type the scooter names in front of a value."""

    BOOL = 0
    UINT8 = 1
    INT8 = 2
    UINT16 = 3
    INT16 = 4
    UINT32 = 5
    INT32 = 6
    UINT64 = 7
    INT64 = 8
    FLOAT = 9
    STRING = 10


SIGNED_TYPES = frozenset({ValueType.INT8, ValueType.INT16, ValueType.INT32, ValueType.INT64})
Value = bool | int | float | str


class PropertyStatus(IntEnum):
    """Results of a read request seen so far; every other number is an error as well."""

    OK = 0x0000
    UNKNOWN_SERVICE = 0xF05D
    UNKNOWN_PROPERTY = 0xF05F


@dataclass(frozen=True, slots=True)
class PropertyReply:
    """What the scooter answered when it was asked for one property."""

    address: PropertyId
    status: int
    value_type: ValueType | None = None
    value: Value | None = None


FRAME_HEADER_LENGTH = 6
FRAME_FLAGS = 0x2000
ADDRESS_AND_STATUS_LENGTH = 5
VALUE_LAYOUT_LENGTH = 2


class Operation(IntEnum):
    """The two operations this integration knows. It has no code that writes a property."""

    READ_REQUEST = 2
    READ_REPLY = 3


def build_read_request(addresses: Iterable[PropertyId], transaction: int) -> bytes:
    """Ask for several properties with one message.

    Each address takes three bytes. Projects that send five, with an empty value behind it,
    get an answer for the first property only: the scooter reads on in steps of three.
    """
    targets = [struct.pack("<BH", address.service, address.number) for address in addresses]
    length = FRAME_HEADER_LENGTH + sum(map(len, targets))
    header = struct.pack("<HHBB", length | FRAME_FLAGS, transaction,
                         Operation.READ_REQUEST, len(targets))
    return header + b"".join(targets)


def parse_read_reply(message: bytes) -> tuple[PropertyReply, ...]:
    """Decode a decrypted message; empty if it does not answer a read request.

    After the header, for every property: service u8, number u16, status u16. A value that
    exists follows as its type in the upper four and its length in the lower twelve bits of
    an u16, then the value itself.
    """
    if len(message) < FRAME_HEADER_LENGTH or message[4] != Operation.READ_REPLY:
        return ()
    replies, rest = [], message[FRAME_HEADER_LENGTH:]
    while len(rest) >= ADDRESS_AND_STATUS_LENGTH:
        reply, rest = _split_off_reply(rest)
        replies.append(reply)
    return tuple(replies)


def _split_off_reply(raw: bytes) -> tuple[PropertyReply, bytes]:
    """The first property of a reply and the bytes behind it."""
    service, number, status = struct.unpack_from("<BHH", raw)
    address, rest = PropertyId(service, number), raw[ADDRESS_AND_STATUS_LENGTH:]
    if status != PropertyStatus.OK or len(rest) < VALUE_LAYOUT_LENGTH:
        return PropertyReply(address, status), rest
    layout = int.from_bytes(rest[:VALUE_LAYOUT_LENGTH], "little")
    end = VALUE_LAYOUT_LENGTH + (layout & 0x0FFF)
    if len(rest) < end:
        return PropertyReply(address, status), b""
    try:
        value_type = ValueType(layout >> 12)
    except ValueError:
        return PropertyReply(address, status), rest[end:]
    value = _decode_value(value_type, rest[VALUE_LAYOUT_LENGTH:end])
    return PropertyReply(address, status, value_type, value), rest[end:]


def _decode_value(value_type: ValueType, raw: bytes) -> Value | None:
    if value_type is ValueType.STRING:
        return raw.decode("utf-8", errors="replace").strip("\x00 ")
    if value_type is ValueType.FLOAT:
        return struct.unpack("<f", raw)[0] if len(raw) == 4 else None
    if not raw:
        return None
    number = int.from_bytes(raw, "little", signed=value_type in SIGNED_TYPES)
    return bool(number) if value_type is ValueType.BOOL else number
