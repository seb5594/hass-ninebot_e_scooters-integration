"""Xiaomi's own identifiers of its scooters.

Every Xiaomi device broadcasts a product number, and the Xiaomi account of its owner lists
it under a cloud model such as dreame.scooter.p2301. Unlike the Bluetooth name, neither of
them can be changed. Both come from the public product list on https://home.miot-spec.com,
where the product number is called pdId.
"""

from __future__ import annotations

from typing import NamedTuple


class XiaomiProduct(NamedTuple):
    """One edition of a scooter; editions for different countries share a model."""

    number: int
    cloud_model: str
    # Name of the profile in profiles.py.
    model: str


# Only scooters the integration can read. The numbers of the 1S, the 4 Pro (2nd Gen) and
# the 5 Pro were also seen on real scooters.
XIAOMI_PRODUCTS = (
    XiaomiProduct(0x0156, "ninebot.scooter.v1", "Mi Electric Scooter"),
    XiaomiProduct(0x035C, "ninebot.scooter.v2", "Mi Electric Scooter Pro"),
    XiaomiProduct(0x061C, "ninebot.scooter.v3", "Mi Electric Scooter 1S"),
    XiaomiProduct(0x0766, "ninebot.scooter.v4", "Mi Electric Scooter Pro 2"),
    XiaomiProduct(0x089E, "ninebot.scooter.v5", "Mi Electric Scooter Essential"),
    XiaomiProduct(0x0964, "ninebot.scooter.v6", "Mi Electric Scooter 1S"),
    XiaomiProduct(0x191A, "dreame.scooter.p2301", "Xiaomi Electric Scooter 4 Ultra"),
    XiaomiProduct(0x2F2B, "dreame.scooter.p2301g", "Xiaomi Electric Scooter 4 Ultra"),
    XiaomiProduct(0x403D, "xiaomi.scooter.t2336", "Xiaomi Electric Scooter 4 Pro (2nd Gen)"),
    XiaomiProduct(0x5196, "xiaomi.scooter.0005", "Xiaomi Electric Scooter 5"),
    XiaomiProduct(0x50D3, "xiaomi.scooter.5pro", "Xiaomi Electric Scooter 5 Pro"),
    XiaomiProduct(0x52AE, "xiaomi.scooter.5max", "Xiaomi Electric Scooter 5 Max"),
)
PRODUCTS_BY_NUMBER = {product.number: product for product in XIAOMI_PRODUCTS}
PRODUCTS_BY_CLOUD_MODEL = {product.cloud_model: product for product in XIAOMI_PRODUCTS}
