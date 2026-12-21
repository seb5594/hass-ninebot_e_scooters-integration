"""Pair during setup against a simulated scooter, with the real flow-pairing module."""

import asyncio
import importlib
import sys
from types import SimpleNamespace

import pytest

from scooter_simulator import SimulatedGattClient, SimulatedScooter
from test_e2_pro import E2_PRO_BOARDS, NAME, SERIAL
from test_runtime_import import runtime  # noqa: F401  (fixture)

MODULE = "custom_components.ninebot_e_scooters.runtime.flow_pairing"


class Notices:
    def __init__(self):
        self.created = []
        self.dismissed = []

    def async_create(self, hass, message, title, notification_id):
        self.created.append(notification_id)

    def async_dismiss(self, hass, notification_id):
        self.dismissed.append(notification_id)


@pytest.fixture
def flow_pairing(runtime, monkeypatch):  # noqa: F811
    monkeypatch.delitem(sys.modules, MODULE, raising=False)
    module = importlib.import_module(MODULE)
    notices = Notices()
    monkeypatch.setattr(module, "persistent_notification", notices)
    monkeypatch.setattr(module, "PAIRING_RETRY_PAUSE", 0)
    monkeypatch.setattr(module, "PAIRING_REPLY_TIMEOUT", 0.05)
    monkeypatch.setattr(module, "PAIRING_TIMEOUT", 1.0)

    def attempt(client):
        async def connect(_device, _name):
            if isinstance(client, Exception):
                raise client
            return client

        monkeypatch.setattr(module, "_async_connect", connect)
        return asyncio.run(module.async_attempt_pairing(None, object(), NAME, "flow-1"))

    return SimpleNamespace(module=module, notices=notices, attempt=attempt)


def test_first_pairing_shows_the_notice_only_while_the_button_is_awaited(flow_pairing):
    scooter = SimulatedScooter(NAME, SERIAL, E2_PRO_BOARDS, pings_until_button_press=2)
    client = SimulatedGattClient(scooter)
    outcome = flow_pairing.attempt(client)
    assert outcome.protocol == "ble129" and outcome.error is None
    assert scooter.stored_password == outcome.app_key
    assert scooter.commands() == [0x5B, 0x5C, 0x5C, 0x5C, 0x5D]
    assert flow_pairing.notices.created == ["ninebot_e_scooters_pair_flow-1"]
    assert flow_pairing.notices.dismissed == ["ninebot_e_scooters_pair_flow-1"]
    assert not client.is_connected


def test_a_scooter_that_confirms_at_once_never_raises_the_notice(flow_pairing):
    outcome = flow_pairing.attempt(SimulatedGattClient(SimulatedScooter(NAME, SERIAL, E2_PRO_BOARDS)))
    assert outcome.protocol == "ble129"
    assert flow_pairing.notices.created == []


def test_no_button_press_ends_unpaired_and_takes_the_notice_away(flow_pairing):
    scooter = SimulatedScooter(NAME, SERIAL, E2_PRO_BOARDS, pings_until_button_press=10_000)
    outcome = flow_pairing.attempt(SimulatedGattClient(scooter))
    assert outcome.protocol is None and "timed out" in outcome.error
    assert flow_pairing.notices.created == flow_pairing.notices.dismissed == ["ninebot_e_scooters_pair_flow-1"]


def test_a_silent_scooter_is_not_a_classic_one(flow_pairing):
    scooter = SimulatedScooter(NAME, SERIAL, E2_PRO_BOARDS, handshake_board=0x04)
    outcome = flow_pairing.attempt(SimulatedGattClient(scooter))
    assert outcome.protocol is None and "0x5B" in outcome.error
    assert flow_pairing.notices.created == []


def test_a_connection_that_fails_reports_why(flow_pairing):
    bleak_error = sys.modules["bleak.exc"].BleakError
    outcome = flow_pairing.attempt(bleak_error("failed to discover services, device disconnected"))
    assert outcome.protocol is None and "device disconnected" in outcome.error
    assert flow_pairing.notices.created == []
