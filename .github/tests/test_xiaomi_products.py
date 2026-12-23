"""Tell Xiaomi scooters apart by what they broadcast, before anybody connects to them."""

from types import SimpleNamespace

import pytest

from custom_components.ninebot_e_scooters.helpers.discovery import (
    advertised_model,
    is_scooter_advertisement,
    needs_explicit_model,
)
from custom_components.ninebot_e_scooters.models.profiles import (
    CONFIGURABLE_MODELS,
    PROFILES_BY_NAME,
    XIAOMI,
    XIAOMI_KEY_LOGIN,
    identify_model,
    needs_login_key,
)
from custom_components.ninebot_e_scooters.models.xiaomi_products import (
    PRODUCTS_BY_CLOUD_MODEL,
    PRODUCTS_BY_NUMBER,
    XIAOMI_PRODUCTS,
)

XIAOMI_UUID = "0000fe95-0000-1000-8000-00805f9b34fb"
ULTRA = "Xiaomi Electric Scooter 4 Ultra"

KEY_LOGIN_PRODUCTS = [
    product for product in XIAOMI_PRODUCTS if needs_login_key(PROFILES_BY_NAME[product.model])]
PAIRED_PRODUCTS = [product for product in XIAOMI_PRODUCTS if product not in KEY_LOGIN_PRODUCTS]


def advertisement(number: int, name: str = "dreame scooter") -> SimpleNamespace:
    """The beacon of a Xiaomi device: frame control, product number and a frame counter."""
    beacon = bytes.fromhex("3058") + number.to_bytes(2, "little") + b"\x01"
    return SimpleNamespace(name=name, manufacturer_data={}, service_data={XIAOMI_UUID: beacon})


def cloud_model(product) -> str:
    return product.cloud_model


@pytest.mark.parametrize("product", KEY_LOGIN_PRODUCTS, ids=cloud_model)
def test_the_product_number_names_the_model(product):
    scooter = advertisement(product.number)
    assert is_scooter_advertisement(scooter)
    assert advertised_model(scooter, scooter.name) == product.model


@pytest.mark.parametrize("product", KEY_LOGIN_PRODUCTS, ids=cloud_model)
@pytest.mark.parametrize("spelling", [str.lower, str.upper])
def test_the_factory_name_names_the_model_as_well(product, spelling):
    """It is all there is when the address was entered by hand."""
    name = spelling(product.cloud_model)
    assert is_scooter_advertisement(SimpleNamespace(name=name))
    assert advertised_model(None, name) == product.model
    assert not needs_explicit_model(name)
    finding = identify_model(None, name)
    assert (finding.model, finding.brand, finding.evidence) == (product.model, XIAOMI, "advertisement_name")


@pytest.mark.parametrize("product", PAIRED_PRODUCTS, ids=cloud_model)
def test_older_models_wait_for_their_serial_number(product):
    """Their firmware decides about the protocol, and pairing needs no knowledge of the model."""
    scooter = advertisement(product.number, "MIScooter1234")
    assert is_scooter_advertisement(scooter)
    assert advertised_model(scooter, scooter.name) is None


@pytest.mark.parametrize("number", [
    pytest.param(0x0A4D, id="3-lite"),
    pytest.param(0x1D7F, id="4"),
    pytest.param(0x1791, id="4-pro"),
    pytest.param(0x5CD3, id="5-plus"),
    pytest.param(0x6361, id="6-ultra"),
    pytest.param(0x01AA, id="thermometer"),
])
def test_what_nobody_can_read_yet_is_not_offered(number):
    scooter = advertisement(number)
    assert not is_scooter_advertisement(scooter)
    assert advertised_model(scooter, scooter.name) is None


def test_a_generic_name_alone_does_not_tell_the_model():
    assert needs_explicit_model("dreame scooter")
    assert advertised_model(None, "dreame scooter") is None


@pytest.mark.parametrize("prefix", ["40595", "37829", "40594"])
def test_the_serial_number_confirms_a_4_ultra(prefix):
    finding = identify_model(f"{prefix}/00012345", "dreame scooter")
    assert (finding.model, finding.evidence) == (ULTRA, "serial_prefix")


def test_every_product_belongs_to_a_model_of_the_setup_form():
    assert len(PRODUCTS_BY_NUMBER) == len(PRODUCTS_BY_CLOUD_MODEL) == len(XIAOMI_PRODUCTS)
    assert {product.model for product in XIAOMI_PRODUCTS} <= set(CONFIGURABLE_MODELS)
    asking_for_a_key = {profile.name for profile in PROFILES_BY_NAME.values() if profile.protocol == XIAOMI_KEY_LOGIN}
    assert asking_for_a_key == {product.model for product in KEY_LOGIN_PRODUCTS}


@pytest.mark.parametrize("product", KEY_LOGIN_PRODUCTS, ids=cloud_model)
def test_nothing_can_be_switched_on_a_scooter_nobody_verified(product):
    profile = PROFILES_BY_NAME[product.model]
    assert not profile.writable_settings
    assert not profile.hardware_tested
