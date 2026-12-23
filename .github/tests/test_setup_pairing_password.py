"""Setup takes a password the scooter already knows, and labels the automatic model."""

import asyncio
from dataclasses import dataclass

import pytest

from custom_components.ninebot_e_scooters.models.profiles import (
    AUTO_MODEL,
    LEGACY_AUTO_MODELS,
    configured_model,
    effective_profile,
    identify_model,
)
from test_config_flow_transport_smoke import FakeHass, fake_bt, namespace

ADDRESS = "D8:9B:B1:DD:EE:FF"
NAME = "MIScooter1234"
PASSWORD = "00112233445566778899aabbccddeeff"


@dataclass
class Info:
    address: str
    name: str
    service_uuids: list
    device: object = None


def flow():
    created = namespace["NinebotScooterConfigFlow"]()
    created.hass = FakeHass()
    created.context = {}
    return created


@pytest.fixture(autouse=True)
def one_scooter_in_range():
    fake_bt.devices = [Info(ADDRESS, NAME, [], object())]


def test_a_known_password_skips_the_button_pairing():
    async def scenario():
        setup = flow()
        await setup.async_step_user()
        return await setup.async_step_user({"address": ADDRESS, "pairing_password": PASSWORD.upper()})

    result = asyncio.run(scenario())
    assert result["type"] == "entry"
    assert result["data"] == {"address": ADDRESS, "bluetooth_name": NAME, "app_key": PASSWORD, "paired": True}
    assert "pairing_password" not in result["options"]


@pytest.mark.parametrize("step, user_input", [
    pytest.param("async_step_user", {"address": ADDRESS}, id="user"),
    pytest.param("async_step_retry_scan", {"manual_address": ADDRESS, "manual_name": NAME}, id="retry-scan"),
])
def test_a_malformed_password_keeps_the_form_open(step, user_input):
    async def scenario():
        setup = flow()
        await setup.async_step_user()
        return await getattr(setup, step)({**user_input, "pairing_password": "0011"})

    result = asyncio.run(scenario())
    assert result["type"] == "form"
    assert result["errors"] == {"pairing_password": "invalid_pairing_password"}


def test_a_password_works_with_a_manual_address_too():
    async def scenario():
        return await flow().async_step_retry_scan(
            {"manual_address": ADDRESS, "manual_name": NAME, "pairing_password": PASSWORD})

    result = asyncio.run(scenario())
    assert result["type"] == "entry" and result["data"]["paired"] is True


def test_discovery_confirmation_takes_the_password():
    async def scenario():
        setup = flow()
        setup.context["title_placeholders"] = {"name": NAME}
        setup._discovered_devices[ADDRESS] = fake_bt.devices[0]
        setup._discovery_address = ADDRESS
        wrong = await setup.async_step_bluetooth_confirm({"pairing_password": "zz" * 16})
        right = await setup.async_step_bluetooth_confirm({"pairing_password": PASSWORD})
        return wrong, right

    wrong, right = asyncio.run(scenario())
    assert wrong["errors"] == {"pairing_password": "invalid_pairing_password"}
    assert right["type"] == "entry" and right["data"]["app_key"] == PASSWORD


def test_the_model_list_is_translated_through_its_selector():
    selector = namespace["_model_selector"]()
    assert selector["translation_key"] == "model"
    assert selector["options"][0] == {"value": AUTO_MODEL, "label": "Automatic"}
    assert {"value": "Mi Electric Scooter 1S", "label": "Mi Electric Scooter 1S"} in selector["options"]


@pytest.mark.parametrize("stored", [AUTO_MODEL, *LEGACY_AUTO_MODELS])
def test_entries_of_earlier_releases_stay_automatic(stored):
    assert configured_model(stored) == AUTO_MODEL
    finding = identify_model(None, "E2 Pro 1234")
    assert effective_profile(stored, finding).name == "Ninebot E2 Pro"
