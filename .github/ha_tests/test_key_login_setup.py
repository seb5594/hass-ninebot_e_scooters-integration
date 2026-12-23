"""Setting up a scooter that only answers its owner, inside a genuine Home Assistant.

The scooter and the servers of Xiaomi are the simulators of the regular suite. Everything
in between is real: the dialog, the config entry, the first session and the entities.
"""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.config_entries import RELOAD_AFTER_UPDATE_DELAY, ConfigEntryState  # noqa: E402
from homeassistant.const import CONF_ADDRESS, MAJOR_VERSION, MINOR_VERSION  # noqa: E402
from homeassistant.helpers import device_registry, entity_registry  # noqa: E402
from homeassistant.helpers.translation import async_get_translations  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from pytest_homeassistant_custom_component.common import (  # noqa: E402
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ninebot_e_scooters import config_flow_key, diagnostics  # noqa: E402
from custom_components.ninebot_e_scooters.const import (  # noqa: E402
    CONF_CLOUD_MODEL,
    CONF_LOGIN_KEY,
    CONF_MODEL,
    CONF_PAIRING_PASSWORD,
    CONF_POLL_INTERVAL,
    DOMAIN,
)
from custom_components.ninebot_e_scooters.helpers import xiaomi_cloud  # noqa: E402
from custom_components.ninebot_e_scooters.models.profiles import AUTO_MODEL  # noqa: E402
from custom_components.ninebot_e_scooters.protocols.miot.crypto import unlock_login_key  # noqa: E402
from custom_components.ninebot_e_scooters.runtime import connection, flow_pairing  # noqa: E402

from key_login_simulator import (  # noqa: E402
    LOGIN_KEY,
    XIAOMI_SERVICE,
    Garage,
    KeyLoginClient,
    KeyLoginScooter,
    answer_quickly,
)
from real_scooter import NAME  # noqa: E402
from xiaomi_cloud_simulator import ADDRESS, QR_CODE, SIGN_IN_PAGE, XiaomiServers  # noqa: E402

HA_VERSION = (MAJOR_VERSION, MINOR_VERSION)

ULTRA = "Xiaomi Electric Scooter 4 Ultra"
PIN = "123456"
ACCOUNT_KEY = "0f" * 32
# What a scooter knows whose account key opens with this PIN.
PROTECTED_LOGIN_KEY = unlock_login_key(bytes.fromhex(ACCOUNT_KEY), PIN)
# Frame control, then the product number of the 4 Ultra, then a frame counter.
ULTRA_BEACON = bytes.fromhex("3058" "1a19" "01")


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    answer_quickly(monkeypatch)
    monkeypatch.setattr(xiaomi_cloud, "POLL_PAUSE", 0.001)
    monkeypatch.setattr(config_flow_key, "SIGN_IN_GRACE", 0.05)


@pytest.fixture
def scooter_advertisement():
    """A 4 Ultra whose name tells nothing; the product number of the beacon does."""
    return SimpleNamespace(
        address=ADDRESS, name="dreame scooter", service_uuids=[], connectable=True, time=0.0,
        manufacturer_data={}, service_data={XIAOMI_SERVICE: ULTRA_BEACON}, source="test", rssi=-45,
        device=SimpleNamespace(name="dreame scooter", details={}),
    )


@pytest.fixture
def servers(monkeypatch):
    """The Xiaomi account of the owner; its key is protected with the PIN of the scooter."""
    servers = XiaomiServers(account_key=ACCOUNT_KEY)
    servers.sessions = 0

    def create_session(_hass, *, auto_cleanup):
        assert auto_cleanup is False, "the cookies of the sign-in must not outlive the dialog"
        servers.sessions += 1
        servers.is_closed = False
        return servers

    monkeypatch.setattr(config_flow_key, "async_create_clientsession", create_session)
    return servers


@pytest.fixture
def in_range(monkeypatch, bluetooth_api, scooter_advertisement):
    """Park a scooter next to the Bluetooth adapter; returns the links the dialog opens."""
    def park(scooter: KeyLoginScooter) -> list[KeyLoginClient]:
        links = []

        async def connect(_client_type, _device, _name, **_options):
            links.append(KeyLoginClient(scooter))
            return links[-1]

        bluetooth_api.async_ble_device_from_address.return_value = scooter_advertisement.device
        monkeypatch.setattr(flow_pairing, "establish_connection", connect)
        return links
    return park


class Dialog:
    """The browser's side of one config flow."""

    def __init__(self, hass, result) -> None:
        self._flows = hass.config_entries.flow
        self.flow_id = result["flow_id"]
        self.result = result

    async def send(self, **answers):
        """Submit the current form."""
        self.result = await self._flows.async_configure(self.flow_id, answers)
        return self.result

    async def choose(self, option: str):
        """Click on an option of the current menu."""
        assert self.result["type"] == "menu" and option in self.result["menu_options"]
        return await self.send(next_step_id=option)

    def shows(self, step: str, **errors: str) -> bool:
        return self.result.get("step_id") == step and (self.result.get("errors") or {}) == errors


@pytest.fixture
async def dialog(hass):
    """Add a scooter by hand and stop where the dialog asks for its key."""
    with patch(f"custom_components.{DOMAIN}.async_setup_entry", return_value=True):
        dialog = Dialog(hass, await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"}))
        await dialog.send(**{CONF_ADDRESS: ADDRESS})
        assert dialog.shows("login_key")
        assert dialog.result["description_placeholders"] == {"model": ULTRA}
        yield dialog
        await hass.async_block_till_done()


@pytest.fixture
def entry(hass):
    """A 4 Ultra that was set up before."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, title=ULTRA,
        data={CONF_ADDRESS: ADDRESS, "bluetooth_name": "dreame scooter", CONF_LOGIN_KEY: LOGIN_KEY.hex(),
              "paired": True, CONF_CLOUD_MODEL: "dreame.scooter.p2301"},
        options={CONF_MODEL: ULTRA, CONF_POLL_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    return entry


async def test_the_owner_signs_in_and_enters_the_pin(hass, dialog, servers, in_range):
    links = in_range(KeyLoginScooter(login_key=PROTECTED_LOGIN_KEY))
    await dialog.choose("xiaomi_account")
    assert dialog.shows("xiaomi_account") and dialog.result["last_step"] is False
    assert dialog.result["description_placeholders"] == {"sign_in_url": SIGN_IN_PAGE, "qr_code_url": QR_CODE}

    servers.has_owner_agreed = True
    await dialog.send()
    assert dialog.shows("scooter_pin")
    assert servers.is_closed, "the account is forgotten as soon as the key is known"

    await dialog.send(pin="0000")
    assert dialog.shows("scooter_pin", pin="pin_refused")
    await dialog.send(pin="secret")
    assert dialog.shows("scooter_pin", pin="invalid_pin")

    result = await dialog.send(pin=f" {PIN} ")
    assert result["type"] == "create_entry" and result["title"] == ULTRA
    assert result["options"][CONF_MODEL] == ULTRA
    assert result["data"] == {
        CONF_ADDRESS: ADDRESS, "bluetooth_name": "dreame scooter", "paired": True,
        CONF_LOGIN_KEY: PROTECTED_LOGIN_KEY.hex(), CONF_CLOUD_MODEL: "dreame.scooter.p2301",
    }, "neither the PIN nor the key of the account is kept"
    assert len(links) == 3 and not any(link.is_connected for link in links)


async def test_an_unprotected_key_needs_no_pin(dialog, servers, in_range):
    in_range(KeyLoginScooter())
    servers.key_answer = {"key": LOGIN_KEY.hex(), "encrypt_type": 0}
    servers.has_owner_agreed = True
    await dialog.choose("xiaomi_account")
    assert (await dialog.send())["type"] == "create_entry"


async def test_continuing_too_early_keeps_the_sign_in_page(dialog, servers, in_range):
    in_range(KeyLoginScooter(login_key=PROTECTED_LOGIN_KEY))
    await dialog.choose("xiaomi_account")
    await dialog.send()
    assert dialog.shows("xiaomi_account", base="sign_in_pending")
    assert servers.links == 1, "the page the owner is looking at stays valid"
    servers.has_owner_agreed = True
    await dialog.send()
    assert dialog.shows("scooter_pin")


async def test_an_expired_page_is_replaced(dialog, servers):
    servers.link_lifetime = 0.01
    await dialog.choose("xiaomi_account")
    await dialog.send()
    assert dialog.shows("xiaomi_account", base="sign_in_expired")
    assert servers.links == servers.sessions == 2


@pytest.mark.parametrize("account", [
    pytest.param({"address": "00:00:00:00:00:00"}, id="scooter-unknown"),
    pytest.param({"account_key": None}, id="scooter-shared-by-somebody-else"),
])
async def test_the_account_of_somebody_else_leads_to_another_sign_in(dialog, servers, account):
    servers.__init__(**{"account_key": ACCOUNT_KEY, **account})
    servers.has_owner_agreed, servers.sessions = True, 0
    await dialog.choose("xiaomi_account")
    await dialog.send()
    assert dialog.shows("xiaomi_account", base="no_key_in_account")
    assert servers.links == 2


async def test_a_key_that_was_replaced_since_leads_to_another_sign_in(dialog, servers, in_range):
    in_range(KeyLoginScooter(login_key=bytes(32)))
    servers.key_answer = {"key": LOGIN_KEY.hex(), "encrypt_type": 0}
    servers.has_owner_agreed = True
    await dialog.choose("xiaomi_account")
    await dialog.send()
    assert dialog.shows("xiaomi_account", base="key_refused")


async def test_without_an_answer_from_xiaomi_the_key_can_be_entered(dialog, servers, in_range):
    in_range(KeyLoginScooter())
    servers.request = lambda *_args, **_options: (_ for _ in ()).throw(TimeoutError)
    await dialog.choose("xiaomi_account")
    assert dialog.result["step_id"] == "xiaomi_unreachable"
    await dialog.choose("xiaomi_account")
    assert dialog.result["step_id"] == "xiaomi_unreachable"
    await dialog.choose("manual_key")
    assert dialog.shows("manual_key")


async def test_closing_the_dialog_ends_the_sign_in(hass, dialog, servers):
    await dialog.choose("xiaomi_account")
    hass.config_entries.flow.async_abort(dialog.flow_id)
    await hass.async_block_till_done()
    polls = servers.polls
    assert servers.is_closed
    await hass.async_block_till_done()
    assert servers.polls == polls


async def test_a_key_entered_by_hand_is_tried_as_well(dialog, in_range):
    in_range(KeyLoginScooter(login_key=PROTECTED_LOGIN_KEY))
    await dialog.choose("manual_key")
    await dialog.send(account_key="0f" * 12, pin="12")
    assert dialog.shows("manual_key", account_key="invalid_login_key", pin="invalid_pin")
    await dialog.send(account_key=ACCOUNT_KEY)
    assert dialog.shows("manual_key", base="key_refused")
    (key_field,) = (field for field in dialog.result["data_schema"].schema if field == "account_key")
    assert key_field.default() == ACCOUNT_KEY, "nobody wants to paste it twice"

    result = await dialog.send(account_key=ACCOUNT_KEY.upper(), pin=PIN)
    assert result["type"] == "create_entry"
    assert result["data"][CONF_LOGIN_KEY] == PROTECTED_LOGIN_KEY.hex()
    assert CONF_CLOUD_MODEL not in result["data"]


async def test_a_scooter_out_of_range_can_be_added(dialog):
    await dialog.choose("manual_key")
    assert (await dialog.send(account_key=LOGIN_KEY.hex()))["type"] == "create_entry"


async def test_xiaomi_corrects_a_wrong_choice_of_model(hass, servers, in_range):
    in_range(KeyLoginScooter())
    servers.device["model"] = "xiaomi.scooter.5max"
    servers.key_answer = {"key": LOGIN_KEY.hex(), "encrypt_type": 0}
    servers.has_owner_agreed = True
    with patch(f"custom_components.{DOMAIN}.async_setup_entry", return_value=True):
        dialog = Dialog(hass, await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"}))
        await dialog.send(**{CONF_ADDRESS: ADDRESS, CONF_MODEL: ULTRA})
        await dialog.choose("xiaomi_account")
        result = await dialog.send()
        await hass.async_block_till_done()
    assert result["title"] == result["options"][CONF_MODEL] == "Xiaomi Electric Scooter 5 Max"


async def test_a_nearby_scooter_introduces_itself_with_its_model(hass, scooter_advertisement):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "bluetooth"}, data=scooter_advertisement)
    assert result["step_id"] == "bluetooth_confirm"
    assert result["description_placeholders"]["name"] == ULTRA
    assert CONF_PAIRING_PASSWORD not in result["data_schema"].schema, "somebody would enter the PIN there"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "login_key"


async def test_the_first_visit_fills_the_entities(hass, entry, monkeypatch):
    garage = SimpleNamespace(scooter=KeyLoginScooter(), clients=[])
    monkeypatch.setattr(connection, "establish_connection",
                        lambda *args, **options: Garage.connect(garage, *args, **options))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    garage = Garage(entry.runtime_data, garage.scooter)
    monkeypatch.setattr(connection, "establish_connection", garage.connect)
    async with entry.runtime_data._command_lock:
        pass  # Setup may still be looking for a link left open by an earlier run.
    assert garage.advertise()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    (device,) = device_registry.async_entries_for_config_entry(device_registry.async_get(hass), entry.entry_id)
    assert (device.manufacturer, device.model, device.name) == ("Xiaomi", ULTRA, ULTRA)
    registry = entity_registry.async_get(hass)
    states = {
        item.unique_id.removeprefix(f"{ADDRESS}_"): state.state
        for item in entity_registry.async_entries_for_config_entry(registry, entry.entry_id)
        if (state := hass.states.get(item.entity_id)) is not None
    }
    assert states["battery_percent"] == "54"
    assert float(states["odometer"]) == pytest.approx(456.78)
    assert states["connected"] == "on"
    assert states["charging"] == "off"
    assert not {"locked", "tail_light", "cruise_control"} & set(states), "nothing can be switched"

    report = str(await diagnostics.async_get_config_entry_diagnostics(hass, entry))
    assert "dreame.scooter.p2301" in report and "'1.2': {'type': 'uint8', 'value': 54, 'used': True}" in report
    for private in (LOGIN_KEY.hex(), ADDRESS, "40595/00012345"):
        assert private not in report


async def test_a_refused_key_makes_home_assistant_ask_for_another(hass, entry, monkeypatch, in_range):
    """The owner added the scooter in Mi Home again, which gave it another key."""
    scooter = KeyLoginScooter(login_key=PROTECTED_LOGIN_KEY)
    in_range(scooter)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    garage = Garage(coordinator, scooter)
    monkeypatch.setattr(connection, "establish_connection", garage.connect)
    async with coordinator._command_lock:
        pass
    for _ in range(2):
        garage.let_time_pass(300)
        assert garage.advertise()
        await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.waits_for_login_key and not garage.advertise()

    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth" and flow["step_id"] == "login_key"
    dialog = Dialog(hass, {**flow, "type": "menu", "menu_options": ["xiaomi_account", "manual_key"]})
    await dialog.choose("manual_key")
    result = await dialog.send(account_key=ACCOUNT_KEY, pin=PIN)
    await hass.async_block_till_done()
    assert (result["type"], result["reason"]) == ("abort", "key_saved")
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is not coordinator and not entry.runtime_data.waits_for_login_key
    assert entry.data[CONF_LOGIN_KEY] == PROTECTED_LOGIN_KEY.hex()
    assert entry.title == ULTRA


async def test_the_same_key_gives_the_scooter_another_chance(hass, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    coordinator._ask_owner_for_key()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    dialog = Dialog(hass, {**flow, "type": "menu", "menu_options": ["manual_key"]})
    await dialog.choose("manual_key")
    assert (await dialog.send(account_key=LOGIN_KEY.hex()))["reason"] == "key_saved"
    await hass.async_block_till_done()
    assert entry.runtime_data is not coordinator and entry.state is ConfigEntryState.LOADED


async def test_choosing_such_a_model_in_the_options_asks_for_the_key(hass):
    """The scooter was added under a wrong model, for example with an earlier release."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=ADDRESS, title="dreame scooter",
        data={CONF_ADDRESS: ADDRESS, "bluetooth_name": "dreame scooter", "app_key": "ab" * 16, "paired": False},
        options={CONF_MODEL: "Mi Electric Scooter 1S", CONF_POLL_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    options = await hass.config_entries.options.async_init(entry.entry_id)
    assert CONF_PAIRING_PASSWORD in options["data_schema"].schema
    await hass.config_entries.options.async_configure(
        options["flow_id"], {CONF_POLL_INTERVAL: 10, CONF_MODEL: ULTRA})
    await hass.async_block_till_done()
    garage = Garage(entry.runtime_data, KeyLoginScooter())
    async with entry.runtime_data._command_lock:
        pass
    assert garage.advertise()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth" and flow["step_id"] == "login_key"
    options = await hass.config_entries.options.async_init(entry.entry_id)
    assert CONF_PAIRING_PASSWORD not in options["data_schema"].schema
    hass.config_entries.options.async_abort(options["flow_id"])

    # The reported range starts disabled on a 1S and enabled on the new model. Home Assistant
    # reloads an entry some time after one of its sensors was enabled, and that closes the dialog.
    # So this has to wait until the owner has entered the key.
    async def let_home_assistant_reload():
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=RELOAD_AFTER_UPDATE_DELAY + 1))
        await hass.async_block_till_done()

    coordinator = entry.runtime_data
    await let_home_assistant_reload()
    assert entry.runtime_data is coordinator
    (still_open,) = hass.config_entries.flow.async_progress()
    assert still_open["flow_id"] == flow["flow_id"]

    dialog = Dialog(hass, {**flow, "type": "menu", "menu_options": ["manual_key"]})
    await dialog.choose("manual_key")
    assert (await dialog.send(account_key=LOGIN_KEY.hex()))["reason"] == "key_saved"
    await hass.async_block_till_done()
    registry = entity_registry.async_get(hass)
    reported_range = registry.async_get_entity_id("sensor", DOMAIN, f"{ADDRESS}_remaining_range")
    assert registry.async_get(reported_range).disabled_by is None
    await let_home_assistant_reload()
    assert entry.state is ConfigEntryState.LOADED and not entry.runtime_data.lacks_login_key


@pytest.mark.skipif(HA_VERSION < (2024, 4), reason="reconfigure flows arrived in 2024.4")
async def test_replacing_an_older_scooter_by_one_with_a_key(hass):
    """The other direction works like that as well: no credentials of the old scooter remain."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="D8:9B:B1:DD:EE:FF", title=NAME,
        data={CONF_ADDRESS: "D8:9B:B1:DD:EE:FF", "bluetooth_name": NAME, "app_key": "ab" * 16, "paired": True},
        options={CONF_MODEL: "Mi Electric Scooter 1S", CONF_POLL_INTERVAL: 10},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    dialog = Dialog(hass, await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}))
    await dialog.send(**{CONF_ADDRESS: ADDRESS, CONF_MODEL: AUTO_MODEL})
    assert dialog.shows("login_key")
    await dialog.choose("manual_key")
    result = await dialog.send(account_key=LOGIN_KEY.hex())
    await hass.async_block_till_done()
    assert (result["type"], result["reason"]) == ("abort", "scooter_replaced")
    assert entry.title == entry.runtime_data.model == ULTRA
    assert "app_key" not in entry.data and entry.data[CONF_LOGIN_KEY] == LOGIN_KEY.hex()
    assert entry.unique_id == entry.runtime_data.address == ADDRESS


async def test_every_step_has_a_text(hass):
    texts = await async_get_translations(hass, "en", "config", {DOMAIN})
    for step in ("login_key", "xiaomi_account", "scooter_pin", "manual_key", "xiaomi_unreachable"):
        assert texts[f"component.{DOMAIN}.config.step.{step}.title"]
        assert texts[f"component.{DOMAIN}.config.step.{step}.description"]
