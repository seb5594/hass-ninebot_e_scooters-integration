"""One logged-in Bluetooth connection to a scooter that asks for the owner's key.

    link = MiotLink(client, login_key)      # an already connected Bleak client
    await link.async_open()                 # subscribe and log in
    replies = await link.async_read([PropertyId(1, 2), PropertyId(1, 4)])
    link.close()                            # disconnecting stays with the owner of the client

The scooter also sends messages nobody asked for. Unless each of them is acknowledged it
stops answering, so one task serves everything that arrives and passes on what matters.
Reads are not queued: the caller waits for one before it starts the next.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from enum import IntEnum
from functools import partial
from itertools import takewhile
from typing import Any, NamedTuple, TypeVar

from cryptography.exceptions import InvalidTag

from ...helpers.utilities import TIMEOUT_ERRORS, timeout
from ..constants import AUTH_SERVICE_UUID
from .crypto import PUBLIC_POINT_LENGTH, LoginExchange, MessageCipher, login_proof
from .frames import (
    COMPLETE,
    READY,
    SINGLE_MESSAGE_RECEIVED,
    Acknowledgement,
    Announcement,
    Channel,
    Fragment,
    IncomingMessage,
    Limits,
    PropertyId,
    PropertyReply,
    SingleMessage,
    TransferStatus,
    build_read_request,
    parse_packet,
    parse_read_reply,
    split_message,
)

# Characteristics of the service; what each one carries differs from older Xiaomi devices.
MODULE_VERSION_UUID = "00000004-0000-1000-8000-00805f9b34fb"
CONTROL_UUID = "00000010-0000-1000-8000-00805f9b34fb"
LOGIN_UUID = "00000016-0000-1000-8000-00805f9b34fb"
PROPERTY_REQUEST_UUID = "0000001a-0000-1000-8000-00805f9b34fb"
PROPERTY_REPLY_UUID = "0000001b-0000-1000-8000-00805f9b34fb"
NOTIFYING_UUIDS = (CONTROL_UUID, LOGIN_UUID, PROPERTY_REQUEST_UUID, PROPERTY_REPLY_UUID)
# Several Bleak releases subscribe through a socket otherwise, which loses notifications.
BLUEZ_NOTIFY_OPTIONS = {"use_start_notify": True}

ASK_FOR_LIMITS = bytes((0xA4,))
START_LOGIN = bytes((0x20, 0x00, 0x00, 0x00))

# Fits every connection; the limits below only apply to the login.
PROPERTY_FRAGMENT_SIZE = 18
# What the scooter proposes anyway, for one that never sends its limits.
DEFAULT_LOGIN_FRAGMENT_SIZE = 240

# The scooter names its limits about 1.5 s after the connection.
LIMITS_TIMEOUT = 5.0
# A login that starts sooner after the limits is ignored: 0.4 s were not always enough,
# 0.6 s always were.
LOGIN_START_DELAY = 0.8
LOGIN_TIMEOUT = 8.0
READ_TIMEOUT = 4.0
# One message asks for this many properties; the reply then fits a handful of packets.
PROPERTIES_PER_REQUEST = 8
# The module loses packets that follow each other without a pause.
FRAGMENT_PAUSE = 0.02

_LAST_TRANSACTION = 0xFFFF

T = TypeVar("T")


class MiotLinkError(Exception):
    """The scooter left the documented path, or the connection is gone."""


class NoAnswer(MiotLinkError):
    """The scooter stayed silent."""


class LoginRefused(MiotLinkError):
    """The scooter does not accept this login key."""


class LoginResult(IntEnum):
    """First byte of the scooter's verdict on the control characteristic."""

    ACCEPTED = 0x21
    WRONG_KEY = 0x22
    FAILED = 0x23


class Message(NamedTuple):
    """A complete message and the characteristic it arrived on."""

    characteristic: str
    data: bytes


# None tells whoever waits that the link was closed.
Event = Acknowledgement | Limits | Message | LoginResult | None


class MiotLink:
    """Log in with the owner's key, then read properties."""

    def __init__(self, client: Any, login_key: bytes) -> None:
        self._client = client
        self._login_key = login_key
        self._characteristics: dict[str, Any] = {}
        self._cipher: MessageCipher | None = None
        self._transaction = 0
        self._properties_per_request = PROPERTIES_PER_REQUEST
        self._takes_several_properties = False
        self._fell_silent = False
        self._login_fragment_size = DEFAULT_LOGIN_FRAGMENT_SIZE
        # Two tasks write: whoever waits for an answer and the one that acknowledges.
        self._write_lock = asyncio.Lock()
        self._notifications: asyncio.Queue[tuple[str, bytes]] = asyncio.Queue()
        self._events: asyncio.Queue[Event] = asyncio.Queue()
        self._server: asyncio.Task[None] | None = None
        self._closed = False
        self._failure: Exception | None = None

    @property
    def needs_new_login(self) -> bool:
        """Whether this session is of no more use, although the scooter may still be connected."""
        return self._fell_silent or self._cipher is None or self._cipher.is_used_up

    async def async_open(self) -> None:
        """Subscribe to the scooter and log in; raises LoginRefused for a wrong key."""
        self._find_characteristics()
        self._server = asyncio.create_task(self._serve_notifications())
        for uuid in NOTIFYING_UUIDS:
            await self._client.start_notify(
                self._characteristics[uuid], partial(self._notification_arrived, uuid),
                bluez=BLUEZ_NOTIFY_OPTIONS)
        await self._agree_on_limits()
        await self._log_in()

    async def async_read(self, addresses: Iterable[PropertyId]) -> tuple[PropertyReply, ...]:
        """Ask for these properties, in this order.

        A scooter that falls silent on the way still gets its earlier answers through, so
        the result can end early. Raises NoAnswer if there is no answer at all.
        """
        pending, replies = list(addresses), []
        while pending:
            try:
                answered = await self._ask_twice(pending)
            except NoAnswer:
                self._fell_silent = True
                if not replies:
                    raise
                break
            replies.extend(answered)
            del pending[:len(answered)]
        return tuple(replies)

    async def async_module_version(self) -> str | None:
        """Version of the Bluetooth module, readable without a login."""
        characteristic = self._characteristics.get(MODULE_VERSION_UUID)
        if characteristic is None:
            return None
        async with timeout(READ_TIMEOUT):
            raw = await self._client.read_gatt_char(characteristic)
        version = bytes(raw).split(b"\x00")[0].decode("ascii", errors="replace").strip()
        return version if version.isprintable() and version else None

    def close(self) -> None:
        """Stop serving the scooter and wake up whoever still waits for it."""
        self._closed = True
        if self._server is not None:
            self._server.cancel()
            self._server = None
        self._events.put_nowait(None)

    def _find_characteristics(self) -> None:
        service = self._client.services.get_service(AUTH_SERVICE_UUID)
        if service is None:
            raise MiotLinkError("The scooter does not offer the Xiaomi Bluetooth service")
        self._characteristics = {
            uuid: characteristic for uuid in (MODULE_VERSION_UUID, *NOTIFYING_UUIDS)
            if (characteristic := service.get_characteristic(uuid)) is not None}
        missing = [uuid[4:8] for uuid in NOTIFYING_UUIDS if uuid not in self._characteristics]
        if missing:
            raise MiotLinkError(f"The scooter lacks the characteristics {', '.join(missing)}")

    async def _agree_on_limits(self) -> None:
        """Ask for the transfer limits and give the scooter time to apply them."""
        await self._write(CONTROL_UUID, ASK_FOR_LIMITS)
        try:
            async with timeout(LIMITS_TIMEOUT):
                while not isinstance(await self._next_event(), Limits):
                    pass
        except TIMEOUT_ERRORS:
            pass  # They have been the same on every scooter, so try the login with those.
        await asyncio.sleep(LOGIN_START_DELAY)

    async def _log_in(self) -> None:
        exchange = LoginExchange()
        await self._write(CONTROL_UUID, START_LOGIN)
        scooter_point = await self._exchange(
            LOGIN_UUID, Channel.PUBLIC_POINT,
            split_message(exchange.public_point, self._login_fragment_size),
            _public_point_in, LOGIN_TIMEOUT)
        try:
            keys = exchange.session_keys(scooter_point, self._login_key)
        except ValueError as err:
            raise MiotLinkError("The scooter sent an invalid public key") from err
        await self._exchange(
            LOGIN_UUID, Channel.LOGIN_PROOF,
            split_message(login_proof(keys, scooter_point), self._login_fragment_size),
            _acceptance_in, LOGIN_TIMEOUT)
        self._cipher = MessageCipher(keys)

    async def _exchange(self, characteristic: str, channel: Channel, fragments: tuple[Fragment, ...],
                        answer_in: Callable[[Event], T | None], seconds: float) -> T:
        """Send one message and return the first event that `answer_in` recognizes.

        The answer may overtake the last acknowledgement, so only the answer ends the wait.
        """
        self._forget_events()
        await self._write(characteristic, Announcement(channel, len(fragments)).build())
        try:
            async with timeout(seconds):
                while True:
                    event = await self._next_event()
                    if isinstance(event, Acknowledgement):
                        await self._send(characteristic, _wanted_fragments(fragments, event))
                    elif (answer := answer_in(event)) is not None:
                        return answer
        except TIMEOUT_ERRORS as err:
            raise NoAnswer(f"The scooter did not answer on channel {channel.name}") from err

    def _forget_events(self) -> None:
        """Drop what belongs to an earlier message."""
        while not self._events.empty():
            self._events.get_nowait()

    async def _next_event(self) -> Event:
        """Wait for the scooter; raises if it refused the key or the link was closed."""
        event = None if self._closed else await self._events.get()
        if event is None:
            raise MiotLinkError("The Bluetooth connection was closed") from self._failure
        if event in (LoginResult.WRONG_KEY, LoginResult.FAILED):
            raise LoginRefused(f"The scooter refused the login with {event:#04x}")
        return event

    async def _ask_twice(self, pending: list[PropertyId]) -> tuple[PropertyReply, ...]:
        """Ask for as many of these properties as fit one request, again if need be."""
        try:
            return await self._ask_for(pending[:self._properties_per_request])
        except NoAnswer:
            # Every scooter misses a request now and then. One that never answered several
            # properties at once may only take a single one, so ask for no more than that.
            if not self._takes_several_properties:
                self._properties_per_request = 1
            return await self._ask_for(pending[:self._properties_per_request])

    async def _ask_for(self, group: list[PropertyId]) -> tuple[PropertyReply, ...]:
        """Send one request; at least its first property is answered, or NoAnswer raised."""
        self._transaction = self._transaction % _LAST_TRANSACTION + 1
        request = self._cipher.encrypt(build_read_request(group, self._transaction))
        replies = await self._exchange(
            PROPERTY_REQUEST_UUID, Channel.PROPERTIES,
            split_message(request, PROPERTY_FRAGMENT_SIZE),
            partial(self._replies_about, group), READ_TIMEOUT)
        self._takes_several_properties |= len(replies) > 1
        return replies

    def _replies_about(
        self, group: list[PropertyId], event: Event,
    ) -> tuple[PropertyReply, ...] | None:
        """The replies to this request; everything else the scooter sends is ignored."""
        if not isinstance(event, Message):
            return None
        try:
            replies = parse_read_reply(self._cipher.decrypt(event.data))
        except InvalidTag:
            return None
        in_order = takewhile(lambda pair: pair[0] == pair[1].address, zip(group, replies))
        return tuple(reply for _address, reply in in_order) or None

    async def _write(self, characteristic: str, packet: bytes) -> None:
        async with self._write_lock:
            await self._client.write_gatt_char(
                self._characteristics[characteristic], packet, response=False)

    async def _send(self, characteristic: str, fragments: tuple[Fragment, ...]) -> None:
        for fragment in fragments:
            await self._write(characteristic, fragment.build())
            await asyncio.sleep(FRAGMENT_PAUSE)

    def _notification_arrived(self, characteristic: str, _sender: Any, raw: bytearray) -> None:
        """Bleak calls this for every packet; answering it needs a task."""
        self._notifications.put_nowait((characteristic, bytes(raw)))

    async def _serve_notifications(self) -> None:
        """Acknowledge what the scooter sends, in the order in which it arrives."""
        incoming: dict[str, IncomingMessage] = {}
        try:
            while True:
                characteristic, raw = await self._notifications.get()
                if characteristic == CONTROL_UUID:
                    self._note_login_result(raw)
                else:
                    await self._serve_packet(characteristic, raw, incoming)
        except Exception as err:  # Bluetooth backends raise all sorts of errors here.
            self._failure = err
            self.close()

    async def _serve_packet(
        self, characteristic: str, raw: bytes, incoming: dict[str, IncomingMessage],
    ) -> None:
        packet = parse_packet(raw)
        if isinstance(packet, Acknowledgement):
            self._events.put_nowait(packet)
        elif isinstance(packet, Limits):
            self._login_fragment_size = packet.fragment_size
            await self._write(characteristic, packet.accept())
            self._events.put_nowait(packet)
        elif isinstance(packet, SingleMessage):
            await self._write(characteristic, SINGLE_MESSAGE_RECEIVED)
            self._events.put_nowait(Message(characteristic, packet.data))
        elif isinstance(packet, Announcement):
            incoming[characteristic] = IncomingMessage(packet)
            await self._write(characteristic, READY)
        elif isinstance(packet, Fragment) and characteristic in incoming:
            message = incoming[characteristic].add(packet)
            if message is not None:
                del incoming[characteristic]
                await self._write(characteristic, COMPLETE)
                self._events.put_nowait(Message(characteristic, message))

    def _note_login_result(self, raw: bytes) -> None:
        try:
            self._events.put_nowait(LoginResult(raw[0]))
        except (IndexError, ValueError):
            pass  # Some other status of the module.


def _wanted_fragments(
    fragments: tuple[Fragment, ...], acknowledgement: Acknowledgement,
) -> tuple[Fragment, ...]:
    """What the scooter still needs: everything once it is ready, later only what got lost."""
    if acknowledgement.status == TransferStatus.READY:
        return fragments
    if acknowledgement.status == TransferStatus.REPEAT:
        return tuple(fragment for fragment in fragments if fragment.number in acknowledgement.repeat)
    return ()


def _public_point_in(event: Event) -> bytes | None:
    if (isinstance(event, Message) and event.characteristic == LOGIN_UUID
            and len(event.data) >= PUBLIC_POINT_LENGTH):
        return event.data[:PUBLIC_POINT_LENGTH]
    return None


def _acceptance_in(event: Event) -> LoginResult | None:
    return event if event is LoginResult.ACCEPTED else None
