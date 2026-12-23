"""Conservative Bluetooth discovery without opening a GATT connection."""

from __future__ import annotations

from typing import Any

from ..protocols.constants import AUTH_SERVICE_UUID
from ..models.profiles import PROFILES_BY_NAME, identify_model, needs_login_key
from ..models.serials import NINEBOT_SERIAL
from ..models.xiaomi_products import PRODUCTS_BY_CLOUD_MODEL, PRODUCTS_BY_NUMBER, XiaomiProduct

SCOOTER_NAME_PREFIXES = ("miscooter", "ninebot", "nbscooter", "segway")

# Company identifiers the Ninebot BLE module puts into its manufacturer data,
# whatever name the owner gave the scooter: 0x424E ("NB") on older generations,
# 0x434E on newer ones. Keep in sync with the bluetooth matchers in manifest.json.
NINEBOT_MANUFACTURER_IDS = (0x424E, 0x434E)

# Xiaomi scooters advertise a MiBeacon frame as service data of the Xiaomi UUID and
# nothing else, so a renamed one has no name or manufacturer data to recognize it by.
# The manifest can only match the UUID; the product number inside the frame tells
# scooters apart from the many other Xiaomi devices.
MIBEACON_PRODUCT_NUMBER = slice(2, 4)


def is_scooter_advertisement(service_info: Any) -> bool:
    """Recognize a scooter by its BLE module first and by its name second.

    A renamed Ninebot still carries the module's manufacturer data and a renamed
    Xiaomi its MiBeacon product ID. Newer Ninebot generations advertise their serial
    number as name instead. A shared Nordic UART UUID alone cannot identify a scooter.
    """
    name = getattr(service_info, "name", None)
    return (
        _has_ninebot_manufacturer_data(service_info)
        or _advertised_product(service_info, name) is not None
        or _has_scooter_name(name)
    )


def advertised_model(service_info: Any | None, name: str) -> str | None:
    """The model of a scooter that asks for its owner's key, None for every other scooter.

    The key has to be known before the first connection, so the model cannot wait for the
    serial number. The older models do: their firmware decides about the protocol as well.
    A scooter whose address was entered by hand has a name but no service info.
    """
    product = _advertised_product(service_info, name)
    if product is None or not needs_login_key(PROFILES_BY_NAME[product.model]):
        return None
    return product.model


def _has_ninebot_manufacturer_data(service_info: Any) -> bool:
    manufacturer_data = getattr(service_info, "manufacturer_data", None) or {}
    return any(company in manufacturer_data for company in NINEBOT_MANUFACTURER_IDS)


def _advertised_product(service_info: Any | None, name: object) -> XiaomiProduct | None:
    """The Xiaomi scooter behind the product number of the beacon, or behind its factory name."""
    service_data = getattr(service_info, "service_data", None) or {}
    beacon = service_data.get(AUTH_SERVICE_UUID) or b""
    number = int.from_bytes(beacon[MIBEACON_PRODUCT_NUMBER], "little")
    return PRODUCTS_BY_NUMBER.get(number) or PRODUCTS_BY_CLOUD_MODEL.get(str(name).casefold())


def _has_scooter_name(name: object) -> bool:
    if not isinstance(name, str):
        return False
    return name.casefold().startswith(SCOOTER_NAME_PREFIXES) or bool(NINEBOT_SERIAL.fullmatch(name))


def needs_explicit_model(name: str) -> bool:
    """A Ninebot Bluetooth name does not select its controller register map, unless it names the model."""
    return not name.casefold().startswith("miscooter") and identify_model(None, name).model is None
