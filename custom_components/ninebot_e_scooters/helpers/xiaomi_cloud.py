"""The Xiaomi account of a scooter's owner, asked once for the key of the scooter.

The owner signs in on a page of Xiaomi, so Home Assistant never sees the password. What
Xiaomi hands out in return stays in memory while the setup dialog is open and is never
logged; error messages name the request, not its address, which carries secrets.

How requests are signed and encrypted is adapted from adrisg/ha-scooter and
wajo666/homeassistant-xiaomi-scooter-elite, which follow Xiaomi-cloud-tokens-extractor
(all MIT, see docs/THIRD_PARTY.md).
"""

from __future__ import annotations

import asyncio
from base64 import b64decode, b64encode
from collections.abc import Mapping
from dataclasses import dataclass, field
import hashlib
import json
import logging
import os
import random
import string
import time
from typing import Any

import aiohttp

from .utilities import TIMEOUT_ERRORS, parse_login_key

_LOGGER = logging.getLogger(__name__)

SIGN_IN_URL = "https://account.xiaomi.com/longPolling/loginUrl"
# What the Mi Home app asks for: a sign-in to the service "xiaomiio".
SIGN_IN_PARAMETERS = {
    "sid": "xiaomiio",
    "callback": "https://sts.api.io.mi.com/sts",
    "qs": "%3Fsid%3Dxiaomiio%26_json%3Dtrue",
    "serviceParam": "",
    "_qrsize": "480",
    "_hasLogo": "false",
    "_locale": "en_GB",
}
# Stands in front of every answer of the sign-in servers.
JSON_MARKER = "&&&START&&&"
DEFAULT_LINK_LIFETIME = 300.0

# Every region has its own servers and knows only the devices that were added there.
REGIONS = ("de", "sg", "us", "ru", "i2", "cn", "tw", "in")

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20)
# The server keeps the question open until the owner has agreed or this time is over.
POLL_TIMEOUT = aiohttp.ClientTimeout(total=25)
POLL_PAUSE = 1.0

# ValueError covers answers that are no JSON, no Base64 or no text.
REQUEST_ERRORS = (aiohttp.ClientError, *TIMEOUT_ERRORS, ValueError)

# The servers throw away the beginning of the RC4 key stream.
RC4_SKIPPED_BYTES = 1024


class XiaomiCloudError(Exception):
    """Xiaomi did not answer, or not in the way this module knows."""


@dataclass(frozen=True, slots=True)
class SignInLink:
    """A page on which the owner allows the sign-in, also as the image of a QR code."""

    url: str
    qr_code_url: str
    poll_url: str = field(repr=False)
    # Seconds until Xiaomi forgets about this page.
    lifetime: float


@dataclass(frozen=True, slots=True)
class _Session:
    """What Xiaomi hands out once the owner has agreed."""

    user_id: int = field(repr=False)
    secret: str = field(repr=False)
    token: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class AccountDevice:
    """Where Xiaomi keeps a device, and which model it is there."""

    device_id: str = field(repr=False)
    cloud_model: str
    region: str


@dataclass(frozen=True, slots=True)
class AccountKey:
    """The Bluetooth key of a scooter, as the account stores it."""

    value: bytes = field(repr=False)
    is_pin_protected: bool


class XiaomiAccount:
    """One sign-in: from the link for the owner to the key of the scooter."""

    def __init__(self, http: aiohttp.ClientSession) -> None:
        """Take an HTTP session of its own, because the sign-in leaves cookies behind."""
        self._http = http
        self._user_agent = _app_user_agent()
        self._session: _Session | None = None

    def close(self) -> None:
        """Forget everything the account handed out."""
        self._session = None
        self._http.detach()

    async def async_request_link(self) -> SignInLink:
        """Ask for a page on which the owner can allow the sign-in."""
        parameters = {**SIGN_IN_PARAMETERS, "_dc": str(int(time.time() * 1000))}
        answer = await self._async_get("sign-in page", SIGN_IN_URL, params=parameters)
        try:
            return SignInLink(
                url=answer["loginUrl"], qr_code_url=answer["qr"], poll_url=answer["lp"],
                lifetime=float(answer.get("timeout", DEFAULT_LINK_LIFETIME)),
            )
        except (KeyError, TypeError, ValueError):
            raise XiaomiCloudError("sign-in page: unknown answer") from None

    async def async_wait_for_owner(self, link: SignInLink) -> bool:
        """Return True once the owner has signed in, False if that did not happen in time.

        Runs in the background of the setup dialog, so a short dropout must not end it.
        """
        clock = asyncio.get_running_loop().time
        deadline = clock() + link.lifetime
        while clock() < deadline:
            try:
                answer = await self._async_get("sign-in", link.poll_url, timeout=POLL_TIMEOUT)
                if "ssecurity" in answer:
                    self._session = await self._async_open_session(answer)
                    return True
            except XiaomiCloudError as err:
                _LOGGER.debug("Still waiting for the owner to sign in to Xiaomi: %s", err)
            await asyncio.sleep(POLL_PAUSE)
        return False

    async def async_find_device(self, address: str) -> AccountDevice | None:
        """Look for a Bluetooth address in all regions; None if the account does not have it."""
        silent_regions = 0
        for region in REGIONS:
            try:
                devices = await self._async_devices(region)
            except XiaomiCloudError as err:
                _LOGGER.debug("Skipping a region of the Xiaomi account: %s", err)
                silent_regions += 1
                continue
            for device in devices:
                if _is_same_address(device.get("mac"), address):
                    return AccountDevice(str(device.get("did")), str(device.get("model", "")), region)
        if silent_regions == len(REGIONS):
            raise XiaomiCloudError("no region answered")
        return None

    async def async_bluetooth_key(self, device: AccountDevice) -> AccountKey | None:
        """Ask for the key of a device; None if the account must not have it."""
        result = await self._async_call(
            device.region, "/share/askbluetoothkey", {"type": "own", "did": device.device_id, "keyid": 0})
        try:
            key = parse_login_key(result.get("key"))
        except ValueError:
            return None
        return AccountKey(key, is_pin_protected=bool(result.get("encrypt_type")))

    async def _async_devices(self, region: str) -> list[dict[str, Any]]:
        """Every device in the homes of the account."""
        owner = self._signed_in_session().user_id
        homes = await self._async_call(region, "/v2/homeroom/gethome", {
            "fg": True, "fetch_share": True, "fetch_share_dev": True, "limit": 300, "app_ver": 7})
        devices: list[dict[str, Any]] = []
        for home in homes.get("homelist") or ():
            try:
                home_number = int(home["id"])
            except (KeyError, TypeError, ValueError):
                raise XiaomiCloudError(f"{region}: unknown kind of home") from None
            page = await self._async_call(region, "/v2/home/home_device_list", {
                "home_owner": owner, "home_id": home_number,
                "limit": 200, "get_split_device": True, "support_smart_home": True})
            devices.extend(page.get("device_info") or ())
        return devices

    async def _async_get(self, purpose: str, url: str, **options: Any) -> dict[str, Any]:
        """Fetch one answer of the sign-in servers."""
        text, _token = await self._async_request("GET", purpose, url, **options)
        try:
            answer = json.loads(text.removeprefix(JSON_MARKER))
        except ValueError:
            raise XiaomiCloudError(f"{purpose}: no JSON") from None
        return answer if isinstance(answer, dict) else {}

    async def _async_open_session(self, consent: Mapping[str, Any]) -> _Session:
        """Trade the owner's consent for the token that the servers of Mi Home accept."""
        try:
            user_id, secret, url = int(consent["userId"]), str(consent["ssecurity"]), str(consent["location"])
        except (KeyError, TypeError, ValueError):
            raise XiaomiCloudError("sign-in: unknown answer") from None
        _text, token = await self._async_request("GET", "sign-in token", url)
        if token is None:
            raise XiaomiCloudError("sign-in token: missing")
        return _Session(user_id, secret, token)

    def _signed_in_session(self) -> _Session:
        if self._session is None:
            raise XiaomiCloudError("nobody has signed in")
        return self._session

    async def _async_call(self, region: str, path: str, question: Mapping[str, Any]) -> dict[str, Any]:
        """Ask the servers of a region something; a refusal is an empty answer."""
        session = self._signed_in_session()
        # The last four bytes are the time in minutes; an old request is refused.
        nonce = os.urandom(8) + int(time.time() // 60).to_bytes(4, "big")
        key = hashlib.sha256(b64decode(session.secret) + nonce).digest()

        host = "api.io.mi.com" if region == "cn" else f"{region}.api.io.mi.com"
        text, _token = await self._async_request(
            "POST", f"{region} {path}", f"https://{host}/app{path}",
            params={
                **_encrypted_question(path, json.dumps(question, separators=(",", ":")), key),
                "ssecurity": session.secret,
                "_nonce": _base64(nonce),
            },
            headers={
                "Accept-Encoding": "identity",
                "Content-Type": "application/x-www-form-urlencoded",
                "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2",
                "MIOT-ENCRYPT-ALGORITHM": "ENCRYPT-RC4",
                # A cookie jar would put quotes around these values.
                "Cookie": "; ".join((
                    f"userId={session.user_id}", f"serviceToken={session.token}",
                    f"yetAnotherServiceToken={session.token}", "locale=en_GB", "channel=MI_APP_STORE")),
            },
        )
        # A long device list takes a moment, which the event loop does not have to spare.
        answer = await asyncio.to_thread(_decrypted_answer, text, key)
        if not isinstance(answer, dict) or answer.get("code") != 0:
            _LOGGER.debug("Xiaomi refused %s %s", region, path)
            return {}
        result = answer.get("result")
        return result if isinstance(result, dict) else {}

    async def _async_request(
        self, method: str, purpose: str, url: str, *, headers: Mapping[str, str] | None = None,
        timeout: aiohttp.ClientTimeout = REQUEST_TIMEOUT, **options: Any,
    ) -> tuple[str, str | None]:
        """Send one request; returns the text of the answer and the token among its cookies."""
        try:
            async with self._http.request(
                method, url, headers={"User-Agent": self._user_agent, **(headers or {})},
                timeout=timeout, **options,
            ) as response:
                text = await response.text()
                status = response.status
                cookies = [step.cookies for step in (*response.history, response)]
        except REQUEST_ERRORS as err:
            # The text of the error would give the address away, and with it the secrets.
            raise XiaomiCloudError(f"{purpose}: {type(err).__name__}") from None
        if status != 200:
            raise XiaomiCloudError(f"{purpose}: HTTP status {status}")
        tokens = [jar["serviceToken"].value for jar in cookies if "serviceToken" in jar]
        return text, tokens[-1] if tokens else None


def _app_user_agent() -> str:
    """Introduce every sign-in as another installation of the Mi Home app."""
    installation = "".join(random.choices(string.ascii_lowercase, k=18))
    device = "".join(random.choices("ABCDE", k=13))
    return f"{installation}-{device} APP/com.xiaomi.mihome APPV/10.5.201"


def _is_same_address(first: object, second: str) -> bool:
    return str(first).replace(":", "").casefold() == second.replace(":", "").casefold()


def _encrypted_question(path: str, question: str, key: bytes) -> dict[str, str]:
    """Encrypt a question and sign it twice: once as it is, and once as it is sent."""
    parameters = {"data": question}
    parameters["rc4_hash__"] = _signature(path, parameters, key)
    parameters = {name: _base64(_rc4(key, value.encode())) for name, value in parameters.items()}
    return {**parameters, "signature": _signature(path, parameters, key)}


def _signature(path: str, parameters: Mapping[str, str], key: bytes) -> str:
    signed = "&".join((
        "POST", path, *(f"{name}={value}" for name, value in parameters.items()), _base64(key)))
    return _base64(hashlib.sha1(signed.encode()).digest())


def _decrypted_answer(text: str, key: bytes) -> Any:
    try:
        return json.loads(_rc4(key, b64decode(text)))
    except ValueError:
        raise XiaomiCloudError("unreadable answer") from None


def _base64(data: bytes) -> str:
    return b64encode(data).decode()


def _rc4(key: bytes, data: bytes) -> bytes:
    """Encrypt or decrypt; `cryptography` is about to drop this outdated cipher."""
    state = list(range(256))
    j = 0
    for i in range(256):
        j = (j + state[i] + key[i % len(key)]) & 0xFF
        state[i], state[j] = state[j], state[i]

    i = j = 0
    result = bytearray()
    for position in range(-RC4_SKIPPED_BYTES, len(data)):
        i = (i + 1) & 0xFF
        j = (j + state[i]) & 0xFF
        state[i], state[j] = state[j], state[i]
        if position >= 0:
            result.append(data[position] ^ state[(state[i] + state[j]) & 0xFF])
    return bytes(result)
