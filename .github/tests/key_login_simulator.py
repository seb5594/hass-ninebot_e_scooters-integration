"""A Xiaomi scooter that only talks to its owner, for tests without hardware.

The scooter's half of the login follows the published protocol descriptions (sources in
docs/XIAOMI_KEY_LOGIN.md) and uses no code of the integration. A mistake on one side
therefore shows up as a refused login or an unreadable message.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from datetime import timedelta
import struct
from types import SimpleNamespace
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESCCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from custom_components.ninebot_e_scooters.protocols.miot import link

XIAOMI_SERVICE = "0000fe95-0000-1000-8000-00805f9b34fb"
MODULE_VERSION, CONTROL, LOGIN, REQUESTS, REPLIES = 0x04, 0x10, 0x16, 0x1A, 0x1B

READY = bytes.fromhex("00000101")
COMPLETE = bytes.fromhex("00000100")
LIMITS = (bytes.fromhex("0000040006f2"), bytes.fromhex("0000040106f2"))
LOGIN_ACCEPTED = bytes.fromhex("21000000")
LOGIN_REFUSED = bytes.fromhex("22000000")

PUBLIC_POINT_CHANNEL, PROOF_CHANNEL, PROPERTY_CHANNEL = 3, 5, 0
FRAGMENT = 18
OK, UNKNOWN_SERVICE, UNKNOWN_PROPERTY = 0x0000, 0xF05D, 0xF05F

# Wire types of the values below, with the format the scooter packs them in.
BOOL, UINT8, INT8, UINT16, FLOAT, STRING = 0, 1, 2, 3, 9, 10
VALUE_FORMATS = {BOOL: "<?", UINT8: "<B", INT8: "<b", UINT16: "<H", FLOAT: "<f"}

LOGIN_KEY = bytes(range(0x40, 0x60))
SERIAL = "40595/00012345"

# A parked 5 Pro with half a battery, as three independent projects describe the properties.
PARKED_SCOOTER = {
    (1, 1): (UINT8, 2), (1, 2): (UINT8, 54), (1, 3): (UINT16, 5432), (1, 4): (FLOAT, 4680.0),
    (1, 5): (FLOAT, 0.0), (1, 7): (FLOAT, 3150.0), (1, 8): (UINT8, 0), (1, 9): (FLOAT, 123.0),
    (2, 1): (FLOAT, 1240.0), (2, 6): (FLOAT, 45678.0),
    (3, 2): (INT8, -4), (3, 3): (INT8, 21), (3, 10): (BOOL, False), (3, 11): (UINT8, 37), (3, 12): (UINT8, 98),
    (4, 3): (STRING, "0108"), (4, 4): (STRING, SERIAL), (4, 5): (STRING, "2.5.3_0037.0018"),
    (4, 7): (STRING, "0022aa00b800000403e8"),
}
PARKED_READINGS = {
    "work_mode": 2, "battery_percent": 54, "battery_capacity_ah": 5.432, "battery_voltage_v": 46.8,
    "battery_current_a": 0.0, "distance_left_km": 31.5, "error_flags": 0, "trip_distance_m": 1230.0,
    "speed_average_kmh": 12.4, "odometer_km": 456.78, "battery_temperature_1_c": -4, "frame_temperature_c": 21,
    "is_charging": False, "battery_charge_cycles": 37, "battery_health_percent": 98,
    "bms_version": "0108", "serial": SERIAL, "firmware_version": "2.5.3_0037.0018",
    "battery_energy_delivered_wh": 0x0022AA, "ble_version": "2.5.3_0037",
}

Packets = list[tuple[int, bytes]]


def answer_quickly(monkeypatch) -> None:
    """Cut the waiting times of the link: the simulator answers at once or not at all."""
    for name, seconds in {"LOGIN_START_DELAY": 0, "FRAGMENT_PAUSE": 0, "LIMITS_TIMEOUT": 0.05,
                          "LOGIN_TIMEOUT": 0.2, "READ_TIMEOUT": 0.05}.items():
        monkeypatch.setattr(link, name, seconds)


class _Outgoing:
    """A message the scooter has announced and sends once the host is ready."""

    def __init__(self, characteristic: int, channel: int, message: bytes) -> None:
        self.characteristic = characteristic
        self._fragments = [message[offset:offset + FRAGMENT] for offset in range(0, len(message), FRAGMENT)]
        self.announcement = struct.pack("<HBBH", 0, 0, channel, len(self._fragments))

    def packets(self) -> Packets:
        return [(self.characteristic, struct.pack("<H", number) + fragment)
                for number, fragment in enumerate(self._fragments, start=1)]


class KeyLoginScooter:
    """Answer the login and property requests of one host at a time."""

    def __init__(self, login_key: bytes = LOGIN_KEY, properties: dict | None = None, *,
                 sends_limits: bool = True, answers_in_one_packet: bool = False,
                 pushes_after_login: bool = False, longest_request: int | None = None,
                 longest_reply: int | None = None) -> None:
        self.login_key = login_key
        self.properties = dict(PARKED_SCOOTER if properties is None else properties)
        # Told outside the properties, by a characteristic that needs no login.
        self.module_version = b"2.5.3_0037"
        # The properties of every request, in the order in which they were asked for.
        self.requests: list[list[tuple[int, int]]] = []
        self.logins = 0
        self.refusals = 0
        # Requests the scooter swallows, as real ones do now and then.
        self.ignored_requests = 0
        # Numbers of the fragments it claims to have lost, once each.
        self.fragments_to_lose: set[int] = set()
        self._sends_limits = sends_limits
        self._answers_in_one_packet = answers_in_one_packet
        self._pushes_after_login = pushes_after_login
        # Properties it takes with one request, and those it answers of them.
        self._longest_request = longest_request
        self._longest_reply = longest_reply
        self.accept_new_link()

    def accept_new_link(self) -> None:
        """Forget everything about the last connection."""
        self._limits_accepted = False
        self._private_key: ec.EllipticCurvePrivateKey | None = None
        self._session: SimpleNamespace | None = None
        self._logged_in = False
        self._last_counter = -1
        self._replies = 0
        self._incoming: dict[int, SimpleNamespace] = {}
        self._outgoing: _Outgoing | None = None

    def ride(self, **changes) -> None:
        """Change values as riding or charging would, by the name of the reading."""
        addresses = {"voltage": (1, 4), "current": (1, 5), "percent": (1, 2), "charging": (3, 10), "odometer": (2, 6)}
        for name, value in changes.items():
            wire_type, _old = self.properties[addresses[name]]
            self.properties[addresses[name]] = (wire_type, value)

    def receive(self, characteristic: int, packet: bytes) -> Packets:
        """Take one packet of the host and return what the scooter sends in reply."""
        if characteristic == CONTROL:
            return self._command(packet)
        number = int.from_bytes(packet[:2], "little")
        if number:
            return self._fragment(characteristic, number, packet[2:])
        kind = packet[2]
        if kind == 0x00:
            channel, fragments = packet[3], int.from_bytes(packet[4:6], "little")
            self._incoming[characteristic] = SimpleNamespace(channel=channel, expected=fragments, parts={})
            return [(characteristic, READY)]
        if kind == 0x01:
            return self._acknowledged(characteristic, packet)
        if kind == 0x03:
            self._outgoing = None
        if kind == 0x05:
            self._limits_accepted = packet[3:] in {limits[3:] for limits in LIMITS}
        return []

    def _command(self, packet: bytes) -> Packets:
        if packet == b"\xa4" and self._sends_limits:
            return [(LOGIN, limits) for limits in LIMITS]
        if packet == bytes.fromhex("20000000") and (self._limits_accepted or not self._sends_limits):
            self._private_key = ec.generate_private_key(ec.SECP256R1())
        return []

    def _fragment(self, characteristic: int, number: int, data: bytes) -> Packets:
        message = self._incoming.get(characteristic)
        if message is None:
            return []
        if number in self.fragments_to_lose:
            self.fragments_to_lose.discard(number)
            return [(characteristic, bytes.fromhex("00000105") + struct.pack("<H", number))]
        message.parts[number] = data
        if len(message.parts) < message.expected:
            return []
        del self._incoming[characteristic]
        content = b"".join(message.parts[part] for part in sorted(message.parts))
        return [(characteristic, COMPLETE), *self._message(characteristic, message.channel, content)]

    def _acknowledged(self, characteristic: int, packet: bytes) -> Packets:
        if self._outgoing is None or characteristic != self._outgoing.characteristic:
            return []
        if packet == READY:
            return self._outgoing.packets()
        if packet == COMPLETE:
            self._outgoing = None
        return []

    def _message(self, characteristic: int, channel: int, content: bytes) -> Packets:
        if characteristic == LOGIN and channel == PUBLIC_POINT_CHANNEL and self._private_key is not None:
            return self._exchange_keys(content)
        if characteristic == LOGIN and channel == PROOF_CHANNEL and self._session is not None:
            return self._judge_proof(content)
        if characteristic == REQUESTS and channel == PROPERTY_CHANNEL and self._logged_in:
            return self._answer_request(content)
        return []

    def _exchange_keys(self, host_point: bytes) -> Packets:
        host_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + host_point)
        shared = self._private_key.exchange(ec.ECDH(), host_key)
        derived = HKDF(hashes.SHA256(), 64, b"smartcfg-login-salt", b"smartcfg-login-info").derive(
            shared + self.login_key)
        point = self._private_key.public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint)[1:]
        self._session = SimpleNamespace(
            point=point, own=AESCCM(derived[:16], 4), host=AESCCM(derived[16:32], 4),
            own_nonce=derived[32:36], host_nonce=derived[36:40])
        return self._send(LOGIN, PUBLIC_POINT_CHANNEL, point)

    def _judge_proof(self, proof: bytes) -> Packets:
        try:
            checksum = self._session.host.decrypt(bytes(range(16, 28)), proof, None)
        except InvalidTag:
            checksum = None
        if checksum != struct.pack("<I", zlib.crc32(self._session.point)):
            self.refusals += 1
            return [(CONTROL, LOGIN_REFUSED)]
        self._logged_in = True
        self.logins += 1
        verdict: Packets = [(CONTROL, LOGIN_ACCEPTED)]
        return verdict + (self._push() if self._pushes_after_login else [])

    def _push(self) -> Packets:
        """A message nobody asked for: the ride mode, as right after the login."""
        notice = bytes.fromhex("0c203f000401010100011003")
        return self._send(REPLIES, PROPERTY_CHANNEL, self._seal(notice))

    def _answer_request(self, content: bytes) -> Packets:
        counter = int.from_bytes(content[:2], "little")
        assert counter > self._last_counter, "the host used a counter twice"
        self._last_counter = counter
        nonce = self._session.host_nonce + struct.pack("<II", 0, counter)
        request = self._session.host.decrypt(nonce, content[2:], None)
        length, transaction, operation, count = struct.unpack_from("<HHBB", request)
        assert length == len(request) | 0x2000
        assert operation == 2, "the integration may only read"
        assert len(request) == 6 + 3 * count
        addresses = list(struct.iter_unpack("<BH", request[6:]))
        self.requests.append(addresses)
        if self._longest_request is not None and count > self._longest_request:
            return []
        if self.ignored_requests:
            self.ignored_requests -= 1
            return []
        if self._outgoing is not None:
            return []  # It still waits for an acknowledgement and answers nothing until then.
        reply = self._reply_about(transaction, addresses[:self._longest_reply])
        return self._send(REPLIES, PROPERTY_CHANNEL, self._seal(reply))

    def _reply_about(self, transaction: int, addresses: list[tuple[int, int]]) -> bytes:
        entries = b"".join(self._entry(*address) for address in addresses)
        header = struct.pack("<HHBB", (6 + len(entries)) | 0x2000, transaction, 3, len(addresses))
        return header + entries

    def _entry(self, service: int, number: int) -> bytes:
        known = self.properties.get((service, number))
        if known is None:
            has_service = any(address[0] == service for address in self.properties)
            return struct.pack("<BHH", service, number, UNKNOWN_PROPERTY if has_service else UNKNOWN_SERVICE)
        wire_type, value = known
        raw = value.encode() if wire_type == STRING else struct.pack(VALUE_FORMATS[wire_type], value)
        return struct.pack("<BHHH", service, number, OK, wire_type << 12 | len(raw)) + raw

    def _seal(self, message: bytes) -> bytes:
        counter = self._replies
        self._replies += 1
        nonce = self._session.own_nonce + struct.pack("<II", 0, counter)
        return struct.pack("<H", counter) + self._session.own.encrypt(nonce, message, None)

    def _send(self, characteristic: int, channel: int, message: bytes) -> Packets:
        self._outgoing = _Outgoing(characteristic, channel, message)
        if self._answers_in_one_packet and characteristic == REPLIES:
            return [(characteristic, struct.pack("<HBB", 0, 2, channel) + message)]
        return [(characteristic, self._outgoing.announcement)]


class KeyLoginClient:
    """Bleak client double that is connected to a simulated scooter."""

    def __init__(self, scooter: KeyLoginScooter, *, characteristics: Iterable[int] | None = None,
                 on_disconnect: Callable[[], None] | None = None) -> None:
        self.is_connected = True
        self.services = _Services(characteristics or (MODULE_VERSION, CONTROL, LOGIN, REQUESTS, REPLIES))
        self._scooter = scooter
        self._callbacks: dict[int, Callable[[object, bytearray], None]] = {}
        self._on_disconnect = on_disconnect
        scooter.accept_new_link()

    async def start_notify(self, characteristic, callback, **_kwargs) -> None:
        self._callbacks[characteristic.number] = callback

    async def write_gatt_char(self, characteristic, packet, response=None) -> None:
        assert response is False, "the scooter expects writes without a response"
        assert self.is_connected, "nobody may write to a closed connection"
        self.deliver(self._scooter.receive(characteristic.number, bytes(packet)))

    async def read_gatt_char(self, characteristic) -> bytearray:
        assert characteristic.number == MODULE_VERSION
        return bytearray(self._scooter.module_version + b"\x00\x00")

    async def disconnect(self) -> None:
        self.is_connected = False

    def deliver(self, packets: Packets) -> None:
        """Notify the host a moment later, as a Bluetooth stack does."""
        for number, packet in packets:
            callback = self._callbacks.get(number)
            if callback is not None:
                asyncio.get_running_loop().call_soon(callback, None, bytearray(packet))

    def push(self) -> None:
        """Let the scooter send a message nobody asked for."""
        self.deliver(self._scooter._push())

    def lose_connection(self) -> None:
        """The scooter was switched on, went out of range or ran flat."""
        self.is_connected = False
        if self._on_disconnect is not None:
            self._on_disconnect()


class _Characteristic:
    def __init__(self, number: int) -> None:
        self.number = number
        self.handle = number
        self.uuid = f"0000{number:04x}-0000-1000-8000-00805f9b34fb"
        self.properties = ("read",) if number == MODULE_VERSION else ("write-without-response", "notify")


class _Service:
    uuid = XIAOMI_SERVICE

    def __init__(self, numbers: Iterable[int]) -> None:
        self.characteristics = [_Characteristic(number) for number in numbers]

    def get_characteristic(self, uuid: str):
        return next((each for each in self.characteristics if each.uuid == uuid), None)


class _Services:
    """Service collection of a scooter that offers nothing but the Xiaomi service."""

    def __init__(self, numbers: Iterable[int]) -> None:
        self._service = _Service(numbers)

    def __iter__(self):
        return iter((self._service,))

    def get_service(self, uuid: str):
        return self._service if uuid == XIAOMI_SERVICE else None

    def get_characteristic(self, uuid: str):
        return self._service.get_characteristic(uuid)


class Garage:
    """A coordinator, its scooter and every Bluetooth connection the two had."""

    def __init__(self, coordinator, scooter: KeyLoginScooter) -> None:
        self.coordinator = coordinator
        self.scooter = scooter
        self.clients: list[KeyLoginClient] = []

    async def connect(self, _client_type, _device, _name, *, disconnected_callback, **_options):
        """Stand in for bleak_retry_connector.establish_connection."""
        client = KeyLoginClient(self.scooter, on_disconnect=lambda: disconnected_callback(client))
        self.clients.append(client)
        return client

    def advertise(self) -> bool:
        """Broadcast once; True if the coordinator wants to connect."""
        name = self.coordinator.device_name
        return self.coordinator.async_on_live_advertisement(SimpleNamespace(
            address=self.coordinator.address, name=name, connectable=True,
            device=SimpleNamespace(name=name, details={}), source="test", rssi=-45))

    def let_time_pass(self, seconds: float) -> None:
        """Move every deadline and time stamp of the coordinator closer."""
        coordinator = self.coordinator
        coordinator._readings_moved_at -= seconds
        coordinator._retry_not_before -= seconds
        coordinator._next_module_version_read_at -= seconds
        for address in coordinator._next_property_read_at:
            coordinator._next_property_read_at[address] -= seconds
        for name in ("_last_telemetry_at", "_last_visit_at"):
            if (seen_at := getattr(coordinator, name)) is not None:
                setattr(coordinator, name, seen_at - timedelta(seconds=seconds))
