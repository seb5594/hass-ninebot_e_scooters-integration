"""Login with the owner's key and the property reads behind it.

Packets marked as captured come from a real Xiaomi Electric Scooter 5 Max and were published
by adrisg/ha-scooter (MIT). Everything else runs against the simulated scooter.
"""

import asyncio
import hashlib
import math

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import pytest

from custom_components.ninebot_e_scooters.protocols.data import ScooterData
from custom_components.ninebot_e_scooters.protocols.miot import crypto, link as link_module
from custom_components.ninebot_e_scooters.protocols.miot.frames import (
    Acknowledgement,
    Announcement,
    Channel,
    Fragment,
    Limits,
    PropertyId,
    PropertyReply,
    PropertyStatus,
    SingleMessage,
    ValueType,
    parse_packet,
    parse_read_reply,
    split_message,
)
from custom_components.ninebot_e_scooters.protocols.miot.link import (
    PROPERTIES_PER_REQUEST,
    LoginRefused,
    MiotLink,
    MiotLinkError,
    NoAnswer,
)
from custom_components.ninebot_e_scooters.protocols.miot.properties import KEY_LOGIN_PROPERTIES
from key_login_simulator import (
    CONTROL,
    LOGIN,
    LOGIN_KEY,
    PARKED_READINGS,
    PARKED_SCOOTER,
    REPLIES,
    KeyLoginClient,
    KeyLoginScooter,
    answer_quickly,
)

BATTERY = PropertyId(1, 2)
PAIRING_SECRET, FACTORY_RESET = PropertyId(3, 6), PropertyId(4, 6)
ALL_PROPERTIES = (*KEY_LOGIN_PROPERTIES.core, *KEY_LOGIN_PROPERTIES.optional)


@pytest.fixture(autouse=True)
def quick_answers(monkeypatch):
    answer_quickly(monkeypatch)


async def open_link(scooter: KeyLoginScooter, login_key: bytes = LOGIN_KEY) -> tuple[MiotLink, KeyLoginClient]:
    client = KeyLoginClient(scooter)
    link = MiotLink(client, login_key)
    await link.async_open()
    return link, client


@pytest.mark.parametrize("captured,expected", [
    ("0000040006f2", Limits(kind=0, packets=6, packet_size=242)),
    ("00000101", Acknowledgement(status=1)),
    ("000000030400", Announcement(channel=Channel.PUBLIC_POINT, fragments=4)),
    ("01006cd60d22", Fragment(1, bytes.fromhex("6cd60d22"))),
])
def test_captured_packets_are_recognized(captured, expected):
    assert parse_packet(bytes.fromhex(captured)) == expected


def test_captured_reply_shows_that_an_address_takes_three_bytes():
    """The request had five bytes per property, so most addresses below were never meant.

    Six properties still got six answers: one message can ask for several.
    """
    reply = bytes.fromhex("2d2001000306010200000001100a0000015df00400005ff00001055df00000005df00107000000049000802244")
    assert parse_read_reply(reply) == (
        PropertyReply(BATTERY, PropertyStatus.OK, ValueType.UINT8, 10),
        PropertyReply(PropertyId(0, 0x0100), PropertyStatus.UNKNOWN_SERVICE),
        PropertyReply(PropertyId(4, 0), PropertyStatus.UNKNOWN_PROPERTY),
        PropertyReply(PropertyId(0, 0x0501), PropertyStatus.UNKNOWN_SERVICE),
        PropertyReply(PropertyId(0, 0), PropertyStatus.UNKNOWN_SERVICE),
        PropertyReply(PropertyId(1, 7), PropertyStatus.OK, ValueType.FLOAT, 650.0),
    )


@pytest.mark.parametrize("packet,expected", [
    (b"", None), (b"\x00", None), (b"\x00\x00", None),
    (bytes.fromhex("000001"), None), (bytes.fromhex("0000000300"), None), (bytes.fromhex("00000400"), None),
    (bytes.fromhex("00000901"), None),
    (bytes.fromhex("0000010502000500"), Acknowledgement(status=5, repeat=(2, 5))),
    (bytes.fromhex("00000200aabb"), SingleMessage(b"\xaa\xbb")),
])
def test_incomplete_and_unknown_packets_are_ignored(packet, expected):
    assert parse_packet(packet) == expected


@pytest.mark.parametrize("message", [
    pytest.param("", id="empty"),
    pytest.param("0c203f000401010100011003", id="ride-mode-changed"),
    pytest.param("0b20010003010102", id="cut-off"),
])
def test_messages_that_answer_no_request_are_ignored(message):
    assert parse_read_reply(bytes.fromhex(message)) == ()


def test_a_reply_that_ends_inside_a_value_keeps_what_came_before():
    whole = "1f2001000302 0102000000 0110 0a 0104000000 0490 00802244"
    cut_off = bytes.fromhex(whole)[:-2]
    assert [reply.value for reply in parse_read_reply(cut_off)] == [10, None]


def test_an_unknown_type_does_not_hide_the_properties_behind_it():
    message = bytes.fromhex("1c2001000302 0101000000 02f0 beef 0102000000 0110 0a")
    assert [(reply.value_type, reply.value) for reply in parse_read_reply(message)] == [
        (None, None), (ValueType.UINT8, 10)]


@pytest.mark.parametrize("value_type,raw,value", [
    (ValueType.BOOL, "01", True), (ValueType.UINT8, "c8", 200), (ValueType.INT8, "f6", -10),
    (ValueType.UINT16, "1027", 10000), (ValueType.INT32, "ffffffff", -1), (ValueType.FLOAT, "0040ce c3", -412.5),
    (ValueType.STRING, "30313038 0000", "0108"), (ValueType.FLOAT, "0040", None), (ValueType.UINT8, "", None),
])
def test_values_are_decoded_by_the_type_the_scooter_names(value_type, raw, value):
    raw = bytes.fromhex(raw)
    layout = (value_type << 12 | len(raw)).to_bytes(2, "little")
    (reply,) = parse_read_reply(bytes.fromhex("0f2001000301 01 0200 0000") + layout + raw)
    assert (reply.value_type, reply.value) == (value_type, value)


def test_the_pin_unlocks_the_key_of_the_xiaomi_account():
    pin_key = hashlib.md5(b"123456").digest()
    encryptor = Cipher(algorithms.AES(pin_key), modes.CBC(bytes.fromhex("7aa4c68c590d4031b980d98b41023800"))).encryptor()
    account_key = encryptor.update(LOGIN_KEY) + encryptor.finalize()
    assert crypto.unlock_login_key(account_key, "123456") == LOGIN_KEY
    assert crypto.unlock_login_key(account_key, "123457") != LOGIN_KEY


def test_fragments_carry_the_whole_message():
    message = bytes(range(64))
    fragments = split_message(message, 18)
    assert [fragment.number for fragment in fragments] == [1, 2, 3, 4]
    assert b"".join(fragment.data for fragment in fragments) == message


async def read_value(link: MiotLink, address: PropertyId):
    (reply,) = await link.async_read([address])
    assert reply.address == address
    return reply.value


@pytest.mark.parametrize("options,requests", [
    pytest.param({}, 3, id="several-at-once"),
    pytest.param({"longest_reply": 1}, 19, id="only-the-first-is-answered"),
    pytest.param({"longest_reply": 5}, 4, id="long-replies-are-cut"),
    pytest.param({"longest_request": 1}, 20, id="takes-one-at-a-time"),
])
def test_every_property_of_a_parked_scooter_is_read(options, requests):
    async def check():
        scooter = KeyLoginScooter(**options)
        link, _client = await open_link(scooter)
        replies = await link.async_read(spec.address for spec in ALL_PROPERTIES)
        assert [reply.address for reply in replies] == [spec.address for spec in ALL_PROPERTIES]
        assert len(scooter.requests) == requests

        data = ScooterData(ble_version=await link.async_module_version())
        assert [KEY_LOGIN_PROPERTIES.apply(data, reply) for reply in replies] == list(ALL_PROPERTIES)
        assert data.as_dict().items() >= PARKED_READINGS.items()
        assert set(PARKED_READINGS) == KEY_LOGIN_PROPERTIES.provided_fields
        link.close()
    asyncio.run(check())


def test_another_key_is_refused():
    async def check():
        scooter = KeyLoginScooter()
        with pytest.raises(LoginRefused):
            await open_link(scooter, bytes(32))
        assert (scooter.logins, scooter.refusals, scooter.requests) == (0, 1, [])
    asyncio.run(check())


@pytest.mark.parametrize("options", [
    pytest.param({"sends_limits": False}, id="limits-never-arrive"),
    pytest.param({"answers_in_one_packet": True}, id="reply-in-one-packet"),
    pytest.param({"pushes_after_login": True}, id="message-nobody-asked-for"),
])
def test_scooters_may_differ_in_how_they_talk(options):
    async def check():
        link, client = await open_link(KeyLoginScooter(**options))
        assert await read_value(link, BATTERY) == 54
        client.push()
        assert await read_value(link, PropertyId(1, 4)) == 4680.0
        link.close()
    asyncio.run(check())


def test_messages_between_two_polls_are_acknowledged_at_once():
    """The scooter waits for that and answers nothing else until then."""
    async def check():
        scooter = KeyLoginScooter()
        link, client = await open_link(scooter)
        client.push()
        await asyncio.sleep(0.01)
        assert scooter._outgoing is None
        link.close()
    asyncio.run(check())


def test_lost_fragments_are_sent_again():
    async def check():
        scooter = KeyLoginScooter()
        link, _client = await open_link(scooter)
        scooter.fragments_to_lose = {1, 2}
        replies = await link.async_read(spec.address for spec in KEY_LOGIN_PROPERTIES.core)
        assert [reply.status for reply in replies] == [PropertyStatus.OK] * 6
        assert len(scooter.requests) == 1
        link.close()
    asyncio.run(check())


def test_a_missed_request_is_repeated_once():
    async def check():
        scooter = KeyLoginScooter()
        link, _client = await open_link(scooter)
        scooter.ignored_requests = 1
        assert await read_value(link, BATTERY) == 54
        assert scooter.requests == [[tuple(BATTERY)]] * 2

        scooter.ignored_requests = 2
        with pytest.raises(NoAnswer):
            await link.async_read([BATTERY])
        assert len(scooter.requests) == 4
        link.close()
    asyncio.run(check())


def test_a_missed_request_does_not_make_the_later_ones_shorter():
    async def check():
        scooter = KeyLoginScooter()
        link, _client = await open_link(scooter)
        group = [spec.address for spec in ALL_PROPERTIES[:PROPERTIES_PER_REQUEST]]
        assert len(await link.async_read(group)) == len(group)

        scooter.ignored_requests = 1
        assert len(await link.async_read(group)) == len(group)
        assert scooter.requests == [[tuple(address) for address in group]] * 3
        link.close()
    asyncio.run(check())


def test_a_scooter_that_falls_silent_keeps_its_earlier_answers():
    async def check():
        scooter = KeyLoginScooter()
        link, _client = await open_link(scooter)
        answer = scooter._answer_request

        def answer_the_first_request_only(content):
            scooter.ignored_requests = 2 if scooter.requests else 0
            return answer(content)

        scooter._answer_request = answer_the_first_request_only
        replies = await link.async_read(spec.address for spec in ALL_PROPERTIES)
        assert [reply.address for reply in replies] == [
            spec.address for spec in ALL_PROPERTIES[:PROPERTIES_PER_REQUEST]]
        link.close()
    asyncio.run(check())


def test_a_late_reply_is_not_taken_for_the_next_one():
    async def check():
        scooter = KeyLoginScooter()
        link, client = await open_link(scooter)
        reading = asyncio.create_task(read_value(link, PropertyId(2, 6)))
        await asyncio.sleep(0)  # The request is announced, but not sent yet.
        late = scooter._seal(scooter._reply_about(1, [tuple(BATTERY)]))
        client.deliver([(REPLIES, bytes.fromhex("00000200") + late)])
        assert await reading == 45678.0
        link.close()
    asyncio.run(check())


@pytest.mark.parametrize("address,status", [
    (PropertyId(1, 99), PropertyStatus.UNKNOWN_PROPERTY), (PropertyId(9, 1), PropertyStatus.UNKNOWN_SERVICE)])
def test_a_property_the_scooter_does_not_know_is_an_answer_too(address, status):
    async def check():
        link, _client = await open_link(KeyLoginScooter())
        unknown, known = await link.async_read([address, BATTERY])
        assert (unknown.address, unknown.status, unknown.value) == (address, status, None)
        assert KEY_LOGIN_PROPERTIES.apply(ScooterData(), unknown) is None
        assert known.value == 54
        link.close()
    asyncio.run(check())


def test_closing_the_link_wakes_up_whoever_waits(monkeypatch):
    monkeypatch.setattr(link_module, "READ_TIMEOUT", 30)

    async def check():
        scooter = KeyLoginScooter()
        link, _client = await open_link(scooter)
        scooter.ignored_requests = 1
        reading = asyncio.create_task(link.async_read([BATTERY]))
        await asyncio.sleep(0.01)
        assert scooter.requests and not reading.done()
        link.close()
        for waiting in (reading, link.async_read([BATTERY])):
            with pytest.raises(MiotLinkError, match="closed"):
                await asyncio.wait_for(waiting, timeout=1)
    asyncio.run(check())


def test_a_bluetooth_error_while_acknowledging_ends_the_link():
    async def check():
        scooter = KeyLoginScooter()
        link, client = await open_link(scooter)
        write = client.write_gatt_char

        async def fail_to_acknowledge(characteristic, packet, response=None):
            if characteristic.number == 0x1B:
                raise OSError("adapter is gone")
            await write(characteristic, packet, response=response)

        client.write_gatt_char = fail_to_acknowledge
        with pytest.raises(MiotLinkError) as failure:
            await link.async_read([BATTERY])
        assert isinstance(failure.value.__cause__, OSError)
    asyncio.run(check())


@pytest.mark.parametrize("characteristics,missing", [((CONTROL, LOGIN), "001a, 001b"), ((0x02,), "0010, 0016")])
def test_missing_characteristics_are_named(characteristics, missing):
    async def check():
        link = MiotLink(KeyLoginClient(KeyLoginScooter(), characteristics=characteristics), LOGIN_KEY)
        with pytest.raises(MiotLinkError, match=missing):
            await link.async_open()
    asyncio.run(check())


def test_a_device_without_the_xiaomi_service_is_refused():
    async def check():
        client = KeyLoginClient(KeyLoginScooter())
        client.services.get_service = lambda _uuid: None
        with pytest.raises(MiotLinkError, match="Xiaomi Bluetooth service"):
            await MiotLink(client, LOGIN_KEY).async_open()
    asyncio.run(check())


def test_an_impossible_public_key_ends_the_login(monkeypatch):
    async def check():
        scooter = KeyLoginScooter()
        monkeypatch.setattr(scooter, "_exchange_keys", lambda _point: scooter._send(LOGIN, 3, bytes(64)))
        with pytest.raises(MiotLinkError, match="public key"):
            await open_link(scooter)
    asyncio.run(check())


def test_a_counter_value_is_never_used_twice(monkeypatch):
    monkeypatch.setattr(crypto, "MAX_MESSAGES", 2)

    async def check():
        link, _client = await open_link(KeyLoginScooter())
        assert not link.needs_new_login
        await link.async_read([BATTERY])
        await link.async_read([BATTERY])
        assert link.needs_new_login
        link.close()
    asyncio.run(check())


@pytest.mark.parametrize("address,value_type,value", [
    pytest.param((1, 2), ValueType.UINT8, 101, id="more-than-full"),
    pytest.param((1, 2), ValueType.FLOAT, 54.0, id="another-type"),
    pytest.param((1, 4), ValueType.FLOAT, 0.0, id="no-voltage"),
    pytest.param((1, 4), ValueType.FLOAT, math.nan, id="not-a-number"),
    pytest.param((2, 6), ValueType.FLOAT, math.inf, id="infinite"),
    pytest.param((3, 10), ValueType.UINT16, 1, id="charging-means-something-else"),
    pytest.param((4, 4), ValueType.STRING, "\x01\x02", id="unreadable-text"),
    pytest.param((4, 4), ValueType.STRING, "", id="empty-text"),
    pytest.param((4, 7), ValueType.STRING, "zz22aa", id="no-hex-digits"),
    pytest.param((4, 7), ValueType.STRING, "0022", id="too-short"),
    pytest.param((6, 1), ValueType.STRING, "0", id="not-in-the-map"),
])
def test_values_that_do_not_fit_the_map_are_dropped(address, value_type, value):
    """A scooter with another property list must not show wrong readings."""
    data = ScooterData()
    reply = PropertyReply(PropertyId(*address), PropertyStatus.OK, value_type, value)
    assert KEY_LOGIN_PROPERTIES.apply(data, reply) is None
    assert data == ScooterData()


def test_the_map_is_read_only_and_leaves_secrets_alone():
    addresses = [spec.address for spec in ALL_PROPERTIES]
    assert len(set(addresses)) == len(addresses)
    assert not {PAIRING_SECRET, FACTORY_RESET} & set(addresses)
    assert KEY_LOGIN_PROPERTIES.writable_fields == frozenset()
    assert {tuple(address) for address in addresses} == set(PARKED_SCOOTER)
