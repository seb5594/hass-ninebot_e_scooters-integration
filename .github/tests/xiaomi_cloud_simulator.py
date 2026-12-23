"""The servers behind a Xiaomi account, for tests without a network.

They take the place of an aiohttp session and check every request the way the real ones
have to: with the token of the sign-in, both signatures and their own RC4.
"""

from __future__ import annotations

import asyncio
from base64 import b64decode, b64encode
import hashlib
from http.cookies import SimpleCookie
import json
from types import SimpleNamespace
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.ciphers import Cipher

try:
    from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
except ImportError:  # before cryptography 43
    from cryptography.hazmat.primitives.ciphers.algorithms import ARC4

ADDRESS = "AA:BB:CC:DD:EE:FF"
SECRET = b64encode(bytes(range(16))).decode()
TOKEN = "token/with+special=="
USER_ID = "1234567890"
DEVICE_ID = "blt.3.scooter"
SKIPPED = bytes(1024)

SIGN_IN_PAGE = "https://account.example/longPolling/login?ticket=secret"
QR_CODE = "https://account.example/pass/qr/login?ticket=secret"
POLL_URL = "https://account.example/lp/s?k=secret"
CONSENT_URL = "https://sts.example/sts?ticket=secret"


class XiaomiServers:
    """An account with one scooter, which is known in a single region."""

    def __init__(self, *, region: str = "de", cloud_model: str = "dreame.scooter.p2301",
                 address: str = ADDRESS, account_key: str | None = None, encrypt_type: int = 1,
                 silent_regions: tuple[str, ...] = (), link_lifetime: float = 300) -> None:
        self.region = region
        self.device = {"did": DEVICE_ID, "name": "Scooter", "model": cloud_model, "mac": address}
        self.key_answer = {"key": account_key, "encrypt_type": encrypt_type}
        self.silent_regions = silent_regions
        self.link_lifetime = link_lifetime
        self.has_owner_agreed = False
        # A dropout while somebody signs in.
        self.failing_polls = 0
        self.links = 0
        self.polls = 0
        # Region and path of every signed request.
        self.calls: list[tuple[str, str]] = []
        self.is_closed = False

    def request(self, method: str, url: str, **options):
        """Take the place of aiohttp.ClientSession.request."""
        assert not self.is_closed, "the sign-in was already forgotten"
        assert options["headers"]["User-Agent"].endswith(" APP/com.xiaomi.mihome APPV/10.5.201")
        assert 0 < options["timeout"].total <= 30
        return _Exchange(self, method, url, options)

    def detach(self) -> None:
        """Take the place of aiohttp.ClientSession.detach."""
        self.is_closed = True

    async def answer(self, method: str, url: str, options: dict) -> SimpleNamespace:
        address = urlsplit(url)
        if address.netloc.endswith("api.io.mi.com"):
            assert method == "POST"
            return self._api(address, options)
        assert method == "GET"
        if address.path == "/longPolling/loginUrl":
            return self._sign_in_page(options["params"])
        if url == POLL_URL:
            return await self._poll()
        assert url == CONSENT_URL
        # The token comes with a redirect, not with the page behind it.
        redirect = _response("", cookies=SimpleCookie({"serviceToken": TOKEN}))
        return _response("ok", history=(redirect,))

    def _sign_in_page(self, parameters: dict[str, str]) -> SimpleNamespace:
        assert parameters["sid"] == "xiaomiio" and parameters["_dc"].isdecimal()
        self.links += 1
        return _json({"loginUrl": SIGN_IN_PAGE, "qr": QR_CODE, "lp": POLL_URL, "timeout": self.link_lifetime})

    async def _poll(self) -> SimpleNamespace:
        self.polls += 1
        if self.failing_polls:
            self.failing_polls -= 1
            return _response("Bad gateway", status=502)
        if not self.has_owner_agreed:
            await asyncio.sleep(0)
            raise asyncio.TimeoutError
        return _json({"userId": int(USER_ID), "ssecurity": SECRET, "location": CONSENT_URL})

    def _api(self, address, options: dict) -> SimpleNamespace:
        host, path = address.netloc.removesuffix("api.io.mi.com").rstrip("."), address.path.removeprefix("/app")
        region = host or "cn"
        self.calls.append((region, path))
        if region in self.silent_regions:
            raise asyncio.TimeoutError
        assert "https" == address.scheme
        cookies = dict(pair.split("=", 1) for pair in options["headers"]["Cookie"].split("; "))
        assert cookies["userId"] == USER_ID
        assert cookies["serviceToken"] == cookies["yetAnotherServiceToken"] == TOKEN

        parameters = options["params"]
        key = hashlib.sha256(b64decode(SECRET) + b64decode(parameters["_nonce"])).digest()
        question = _rc4(key, b64decode(parameters["data"])).decode()
        first_signature = _rc4(key, b64decode(parameters["rc4_hash__"])).decode()
        assert first_signature == _signature(path, {"data": question}, key)
        assert parameters["signature"] == _signature(
            path, {name: parameters[name] for name in ("data", "rc4_hash__")}, key)
        reply = json.dumps(self._result(region, path, json.loads(question)))
        return _response(b64encode(_rc4(key, reply.encode())).decode())

    def _result(self, region: str, path: str, question: dict) -> dict:
        if region != self.region:
            return {"code": 0, "result": {"homelist": None}}
        if path == "/v2/homeroom/gethome":
            return {"code": 0, "result": {"homelist": [{"id": "77"}, {"id": "78"}]}}
        if path == "/v2/home/home_device_list":
            assert question["home_owner"] == int(USER_ID)
            lamp = {"did": "1", "name": "Lamp", "model": "yeelink.light.lamp1", "mac": "11:22:33:44:55:66"}
            return {"code": 0, "result": {"device_info": [lamp] if question["home_id"] == 77 else [self.device]}}
        assert path == "/share/askbluetoothkey"
        assert question == {"type": "own", "did": DEVICE_ID, "keyid": 0}
        if self.key_answer["key"] is None:
            return {"code": -8, "message": "permission denied"}
        return {"code": 0, "result": self.key_answer}


class _Exchange:
    """The context manager aiohttp returns for a request."""

    def __init__(self, servers: XiaomiServers, *request) -> None:
        self._servers = servers
        self._request = request

    async def __aenter__(self) -> SimpleNamespace:
        return await self._servers.answer(*self._request)

    async def __aexit__(self, *_error) -> None:
        return None


def _response(text: str, *, status: int = 200, cookies: SimpleCookie | None = None, history=()) -> SimpleNamespace:
    async def read() -> str:
        return text
    return SimpleNamespace(status=status, text=read, cookies=cookies or SimpleCookie(), history=history)


def _json(answer: dict) -> SimpleNamespace:
    return _response("&&&START&&&" + json.dumps(answer))


def _signature(path: str, parameters: dict[str, str], key: bytes) -> str:
    parts = ["POST", path] + [f"{name}={value}" for name, value in parameters.items()]
    return b64encode(hashlib.sha1("&".join([*parts, b64encode(key).decode()]).encode()).digest()).decode()


def _rc4(key: bytes, data: bytes) -> bytes:
    cipher = Cipher(ARC4(key), mode=None).encryptor()
    cipher.update(SKIPPED)
    return cipher.update(data)
