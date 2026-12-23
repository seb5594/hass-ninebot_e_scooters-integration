"""The owner's key, the login and the encryption of one session.

The login key never crosses the air. Both sides mix it into an ECDH exchange, so a host
without it derives other session keys and its proof is refused.

Adapted from adrisg/ha-scooter (MIT, see docs/THIRD_PARTY.md).
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import zlib

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESCCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

# X and Y of a P-256 point. The marker byte in front of them is never sent.
PUBLIC_POINT_LENGTH = 64
UNCOMPRESSED_POINT_MARKER = b"\x04"

# Mi Home stores the key encrypted with the scooter's PIN and always uses this IV.
PIN_IV = bytes.fromhex("7aa4c68c590d4031b980d98b41023800")

LOGIN_SALT = b"smartcfg-login-salt"
LOGIN_INFO = b"smartcfg-login-info"
LOGIN_PROOF_NONCE = bytes(range(0x10, 0x1C))

TAG_LENGTH = 4
COUNTER_LENGTH = 2
# The counter in front of a message has 16 bits; a used one must not come back.
MAX_MESSAGES = 1 << 16


def unlock_login_key(account_key: bytes, pin: str) -> bytes:
    """Turn the PIN-protected key of the Xiaomi account into the key the scooter knows.

    A wrong PIN cannot be noticed here; the scooter refuses the login with its result.
    """
    pin_key = hashlib.md5(pin.encode(), usedforsecurity=False).digest()
    decryptor = Cipher(algorithms.AES(pin_key), modes.CBC(PIN_IV)).decryptor()
    return decryptor.update(account_key) + decryptor.finalize()


@dataclass(frozen=True, slots=True)
class SessionKeys:
    """Keys and nonce prefixes of one login, named from this host's point of view."""

    receive_key: bytes
    send_key: bytes
    receive_nonce: bytes
    send_nonce: bytes


class LoginExchange:
    """The host's half of one login, with a key pair that is used only once."""

    def __init__(self) -> None:
        self._private_key = ec.generate_private_key(ec.SECP256R1())

    @property
    def public_point(self) -> bytes:
        """X and Y of the public key, as the scooter expects them."""
        encoded = self._private_key.public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint)
        return encoded.removeprefix(UNCOMPRESSED_POINT_MARKER)

    def session_keys(self, scooter_point: bytes, login_key: bytes) -> SessionKeys:
        """Derive the keys of the session; raises ValueError for an impossible point."""
        scooter_key = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256R1(), UNCOMPRESSED_POINT_MARKER + scooter_point)
        shared_secret = self._private_key.exchange(ec.ECDH(), scooter_key)
        # The scooter derives 64 bytes; everything after the first 40 stays unused.
        derived = HKDF(
            algorithm=hashes.SHA256(), length=64, salt=LOGIN_SALT, info=LOGIN_INFO,
        ).derive(shared_secret + login_key)
        return SessionKeys(
            receive_key=derived[0:16], send_key=derived[16:32],
            receive_nonce=derived[32:36], send_nonce=derived[36:40],
        )


def login_proof(keys: SessionKeys, scooter_point: bytes) -> bytes:
    """Show the scooter that this host derived the same keys, and so knows the login key."""
    checksum = zlib.crc32(scooter_point).to_bytes(4, "little")
    return AESCCM(keys.send_key, tag_length=TAG_LENGTH).encrypt(LOGIN_PROOF_NONCE, checksum, None)


class MessageCipher:
    """Encrypt requests and decrypt replies; each direction counts its own messages."""

    def __init__(self, keys: SessionKeys) -> None:
        self._send = AESCCM(keys.send_key, tag_length=TAG_LENGTH)
        self._receive = AESCCM(keys.receive_key, tag_length=TAG_LENGTH)
        self._send_nonce = keys.send_nonce
        self._receive_nonce = keys.receive_nonce
        self._sent = 0

    @property
    def is_used_up(self) -> bool:
        """Whether every counter value was used, so that only a new login can go on."""
        return self._sent >= MAX_MESSAGES

    def encrypt(self, message: bytes) -> bytes:
        """The counter of this message, followed by the encrypted message."""
        counter = self._sent
        self._sent += 1
        encrypted = self._send.encrypt(_nonce(self._send_nonce, counter), message, None)
        return counter.to_bytes(COUNTER_LENGTH, "little") + encrypted

    def decrypt(self, payload: bytes) -> bytes:
        """The message of the scooter; raises InvalidTag if it belongs to another session."""
        counter = int.from_bytes(payload[:COUNTER_LENGTH], "little")
        encrypted = payload[COUNTER_LENGTH:]
        return self._receive.decrypt(_nonce(self._receive_nonce, counter), encrypted, None)


def _nonce(prefix: bytes, counter: int) -> bytes:
    return prefix + bytes(4) + counter.to_bytes(4, "little")
