"""Try a key during setup on a simulated scooter, with the real flow-login module."""

import asyncio
import importlib
import sys
from types import SimpleNamespace

import pytest

from key_login_simulator import LOGIN_KEY, KeyLoginClient, KeyLoginScooter, answer_quickly
from test_runtime_import import runtime  # noqa: F401  (fixture)

RUNTIME = "custom_components.ninebot_e_scooters.runtime"
ADDRESS = "AA:BB:CC:DD:EE:FF"


@pytest.fixture
def try_key(runtime, monkeypatch):  # noqa: F811
    """Try a key on a scooter; None stands for a scooter Home Assistant does not see."""
    answer_quickly(monkeypatch)
    for name in ("flow_pairing", "flow_login"):
        monkeypatch.delitem(sys.modules, f"{RUNTIME}.{name}", raising=False)
    module = importlib.import_module(f"{RUNTIME}.flow_login")

    def attempt(scooter, *, characteristics=None, connection_error=None):
        clients = []

        async def connect(_device, _name):
            if connection_error is not None:
                raise connection_error
            clients.append(KeyLoginClient(scooter, characteristics=characteristics))
            return clients[-1]

        monkeypatch.setattr(module, "async_connect_once", connect)
        monkeypatch.setattr(module, "bluetooth", SimpleNamespace(
            async_ble_device_from_address=lambda hass, address, connectable: scooter and object()))

        async def check():
            verdict = await module.async_check_login_key(None, ADDRESS, "dreame scooter", LOGIN_KEY)
            await asyncio.sleep(0)
            assert asyncio.all_tasks() == {asyncio.current_task()}, "nothing keeps running"
            return verdict

        verdict = asyncio.run(check())
        assert not any(client.is_connected for client in clients), "the scooter is free for the first session"
        return verdict.name, len(clients)

    return attempt


def test_the_right_key_is_accepted(try_key):
    assert try_key(KeyLoginScooter()) == ("ACCEPTED", 1)


def test_a_wrong_key_is_refused_twice(try_key):
    scooter = KeyLoginScooter(login_key=bytes(32))
    assert try_key(scooter) == ("REFUSED", 2)
    assert scooter.refusals == 2


@pytest.mark.parametrize("situation", [
    pytest.param({"scooter": None}, id="out-of-range"),
    pytest.param({"scooter": KeyLoginScooter(), "characteristics": (0x10,)}, id="another-kind-of-device"),
    pytest.param({"scooter": KeyLoginScooter(), "connection_error": TimeoutError()}, id="busy-with-another-app"),
])
def test_a_silent_scooter_has_no_verdict(try_key, situation):
    assert try_key(**situation)[0] == "UNREACHABLE"
