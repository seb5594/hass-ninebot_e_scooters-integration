"""Model identification and capability profiles, independent of BLE transport.

Adding a serial mapping identifies hardware only. Transport and write support
must be confirmed separately before they are enabled for a new family.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from ..protocols.ninebot.packet import DeviceId
from .serials import NINEBOT_SERIAL, inspect_ninebot_serial
from .xiaomi_products import PRODUCTS_BY_CLOUD_MODEL


AUTO_MODEL = "auto"
# What releases up to 2026.12.10.1 stored for the automatic choice.
LEGACY_AUTO_MODELS = frozenset({"Automatisch"})
BLE129 = "xiaomi_ble129"
M365_PRO_CRYPTO = "xiaomi_m365_pro_crypto"
M365_LEGACY = "xiaomi_m365_legacy"
# Newer Xiaomi scooters: only a host with the key of the owner's Xiaomi account may log in.
XIAOMI_KEY_LOGIN = "xiaomi_key_login"
UNVERIFIED = "unverified"

NINEBOT_ES = "ninebot_es"
NINEBOT_MAX = "ninebot_max"
NINEBOT_E = "ninebot_e"
NINEBOT_F = "ninebot_f"
NINEBOT_MAX_G2 = "ninebot_max_g2"
NINEBOT_D = "ninebot_d"
# F3 and Max G3: a vehicle control unit replaces the ESC as the board to ask.
NINEBOT_VCU = "ninebot_vcu"
# Classic ESC layout without a battery board on the bus.
NINEBOT_E2_PRO = "ninebot_e2_pro"

# Families polled through the read-only Ninebot word registers.
NINEBOT_WORD_REGISTER_PROTOCOLS = frozenset({
    NINEBOT_ES, NINEBOT_MAX, NINEBOT_E, NINEBOT_F,
    NINEBOT_MAX_G2, NINEBOT_D, NINEBOT_VCU, NINEBOT_E2_PRO,
})

XIAOMI = "Xiaomi"
SEGWAY_NINEBOT = "Segway-Ninebot"

# Shown when the scooter is known by its board numbering alone.
VCU_GENERATION = "Ninebot F3 / Max G3"
GENERATION_EVIDENCE = "handshake_board"

# Settings the reference scooter accepts and confirms by a readback.
XIAOMI_1S_WRITABLE_SETTINGS = frozenset({
    "work_mode", "kers_mode", "is_lock_on", "is_cruise_on", "is_tail_light_on",
})


@dataclass(frozen=True, slots=True)
class ModelProfile:
    """Describe identification, BLE transport and explicitly permitted writes."""

    name: str
    brand: str
    protocol: str
    serial_prefixes: tuple[str, ...] = ()
    writable_settings: frozenset[str] = frozenset()
    hardware_tested: bool = False
    # Regional editions are recognized by their serial but not offered in the
    # setup form, where the model line they belong to is enough.
    selectable: bool = True


def _ninebot_models(protocol: str, models: str, regional: str = "") -> tuple[ModelProfile, ...]:
    """Read-only profiles for one Ninebot model line, named like their serial hint."""
    return (
        *(ModelProfile(f"Ninebot {model}", SEGWAY_NINEBOT, protocol) for model in models.split()),
        *(ModelProfile(f"Ninebot {model}", SEGWAY_NINEBOT, protocol, selectable=False)
          for model in regional.split()),
    )


def _ninebot_named(
    protocol: str, *names: str, hardware_tested: bool = False
) -> tuple[ModelProfile, ...]:
    """Read-only profiles whose marketed name contains a space."""
    return tuple(
        ModelProfile(f"Ninebot {name}", SEGWAY_NINEBOT, protocol, hardware_tested=hardware_tested)
        for name in names
    )


# These serial prefixes identify a marketed model, not its current region or
# actual firmware. Changing the serial in custom firmware can change the hint.
# Sources: https://wiki.scooterhacking.org/doku.php?id=mi365 and
# https://github.com/scooterhacking/NinebotCrypto (BLE129 support list).
# German 25700/25701 IDs: https://www.axdiaservice.com/produkt/scooter-datenbestaetigung-anfordern/
PROFILES: tuple[ModelProfile, ...] = (
    ModelProfile("Mi Electric Scooter 1S", XIAOMI, BLE129, ("25699", "25700"),
                 XIAOMI_1S_WRITABLE_SETTINGS, True),
    # Read through this integration on hardware: telemetry only, writes stay off.
    ModelProfile("Mi Electric Scooter Pro 2", XIAOMI, BLE129,
                 ("26354", "30371", "25701", "30372"), hardware_tested=True),
    ModelProfile("Mi Electric Scooter Essential", XIAOMI, BLE129, ("25702", "25600")),
    ModelProfile("Mi Electric Scooter Pro", XIAOMI, M365_PRO_CRYPTO, ("18832", "21886")),
    ModelProfile("Mi Electric Scooter", XIAOMI, M365_LEGACY,
                 ("13678", "13679", "16133", "21074", "16132", "21073", "16349", "16348")),
    ModelProfile("Mi Electric Scooter 3", XIAOMI, UNVERIFIED, ("30807", "30806")),
    ModelProfile("Mi Electric Scooter 3 Lite", XIAOMI, UNVERIFIED),
    ModelProfile("Mi Electric Scooter 4", XIAOMI, UNVERIFIED, ("46442", "46443", "46441", "46440")),
    ModelProfile("Mi Electric Scooter 4 Pro", XIAOMI, UNVERIFIED,
                 ("35802", "38191", "35803", "35804", "35806", "41839")),
    ModelProfile("Mi Electric Scooter 4 Lite", XIAOMI, UNVERIFIED,
                 ("46416", "46419", "46415", "46418", "46417")),
    ModelProfile("Mi Electric Scooter 4 Go", XIAOMI, UNVERIFIED, ("45482", "45480", "45481")),
    # Other projects read the last four of these on real scooters. The 4 Ultra has the same
    # maker and Bluetooth module as the 4 Pro (2nd Gen), but nobody has published a reading of
    # it yet (docs/XIAOMI_KEY_LOGIN.md).
    ModelProfile("Xiaomi Electric Scooter 4 Ultra", XIAOMI, XIAOMI_KEY_LOGIN, ("40595", "37829", "40594")),
    ModelProfile("Xiaomi Electric Scooter 4 Pro (2nd Gen)", XIAOMI, XIAOMI_KEY_LOGIN),
    ModelProfile("Xiaomi Electric Scooter 5", XIAOMI, XIAOMI_KEY_LOGIN),
    ModelProfile("Xiaomi Electric Scooter 5 Pro", XIAOMI, XIAOMI_KEY_LOGIN),
    ModelProfile("Xiaomi Electric Scooter 5 Max", XIAOMI, XIAOMI_KEY_LOGIN),
    # Family entries for scooters whose exact model the owner does not know.
    ModelProfile("Ninebot ES", SEGWAY_NINEBOT, NINEBOT_ES),
    ModelProfile("Ninebot Max", SEGWAY_NINEBOT, NINEBOT_MAX),
    ModelProfile("Ninebot E series", SEGWAY_NINEBOT, NINEBOT_E),
    ModelProfile("Ninebot F series", SEGWAY_NINEBOT, NINEBOT_F),
    ModelProfile(VCU_GENERATION, SEGWAY_NINEBOT, NINEBOT_VCU),
    *_ninebot_models(NINEBOT_ES, "ES1 ES2 ES3 ES4", regional="ES2L"),
    *_ninebot_models(NINEBOT_MAX, "G30 G30P G30D G30E G30LP G30LE G30LD", regional="G30M"),
    *_ninebot_models(NINEBOT_E, "E22 E25 E45", regional="E22D E22E E25A E25D E25E E45D E45E"),
    *_ninebot_models(NINEBOT_F, "F20 F25 F30 F40 F65",
                     regional="F20A F20D F30D F30E F40A F40D F40E F60 F60A"),
    # The generation after the ones above. The vendor app drives it with the
    # same chained crypto; nobody has reported a result with this integration.
    *_ninebot_named(NINEBOT_MAX_G2, "Max G2", "Max G2E", "Max G2D"),
    *_ninebot_named(NINEBOT_D, "D18", "D28", "D38"),
    # Read through this integration on hardware (docs/E2_PRO_RESEARCH.md):
    # chained crypto on the dashboard, ESC registers, no BMS. The vendor
    # device table lists the others below without the chained crypto (see
    # protocols/research.py), as it does the E2 Pro, so they stay named only
    # until one is read.
    *_ninebot_named(NINEBOT_E2_PRO, "E2 Pro", hardware_tested=True),
    *_ninebot_named(UNVERIFIED, "F2", "F2 Plus", "F2 Pro", "E2", "E2 Plus"),
    # Other projects read an F3, an F3 Pro and a Max G3 this way (see
    # docs/PROTOCOL_SOURCES.md); this integration has no report of its own yet.
    *_ninebot_named(NINEBOT_VCU, "F3", "F3 Pro", "Max G3"),
)

PROFILES_BY_NAME = {profile.name: profile for profile in PROFILES}
# Offered in the setup form. A model name labels a protocol profile; it is not
# proof of support for every dashboard firmware or every writable setting.
CONFIGURABLE_MODELS = (AUTO_MODEL,) + tuple(
    profile.name for profile in PROFILES
    if profile.protocol != UNVERIFIED and profile.selectable
)
PROFILES_BY_PREFIX = {
    prefix: profile for profile in PROFILES for prefix in profile.serial_prefixes
}

XIAOMI_SERIAL = re.compile(r"([0-9]{5})/[0-9]{8}")
XIAOMI_NAME_PREFIX = "miscooter"
NINEBOT_NAME_PREFIXES = ("ninebot", "nbscooter", "segway")
# Factory name of the E2 Pro: the model, then the last four digits of the serial.
E2_PRO_NAME = re.compile(r"E2 Pro [0-9]{4}")


@dataclass(frozen=True, slots=True)
class ModelIdentification:
    """Represent evidence without mistaking a shared BLE version for a model."""

    model: str | None
    brand: str | None
    evidence: str
    serial_prefix: str | None = None


def identify_model(serial: str | bytes | None, advertised_name: str | None = None) -> ModelIdentification:
    """Identify only complete, known scooter serials; names reveal at most a brand.

    The exceptions are the E2 Pro, whose factory name carries the model, and newer Xiaomi
    scooters, which advertise their cloud model as name.
    """
    if isinstance(serial, bytes):
        serial = serial.rstrip(b"\x00").decode("ascii", errors="replace")
    # The E2 Pro pads its advertised name with NUL bytes.
    advertised_name = (advertised_name or "").rstrip("\x00")
    name = advertised_name.casefold()
    # Newer Ninebot generations advertise their serial as Bluetooth name.
    ninebot = inspect_ninebot_serial(serial) or inspect_ninebot_serial(advertised_name)
    if ninebot is not None:
        # Serial variants refine the display; family profiles retain the same adapter.
        concrete = f"Ninebot {ninebot.model_hint}" if ninebot.model_hint else None
        model = concrete if concrete in PROFILES_BY_NAME else ninebot.family
        return ModelIdentification(model, SEGWAY_NINEBOT, "ninebot_serial", ninebot.series)
    match = XIAOMI_SERIAL.fullmatch(serial or "")
    if match:
        prefix = match.group(1)
        profile = PROFILES_BY_PREFIX.get(prefix)
        if profile is not None:
            return ModelIdentification(profile.name, profile.brand, "serial_prefix", prefix)
        return ModelIdentification(
            None, XIAOMI if name.startswith(XIAOMI_NAME_PREFIX) else None,
            "unknown_serial_prefix", prefix,
        )
    if E2_PRO_NAME.fullmatch(advertised_name):
        return ModelIdentification("Ninebot E2 Pro", SEGWAY_NINEBOT, "advertisement_name")
    if (product := PRODUCTS_BY_CLOUD_MODEL.get(name)) is not None:
        return ModelIdentification(product.model, XIAOMI, "advertisement_name")
    if name.startswith(XIAOMI_NAME_PREFIX):
        return ModelIdentification(None, XIAOMI, "advertisement_name")
    if name.startswith(NINEBOT_NAME_PREFIXES) or NINEBOT_SERIAL.fullmatch(advertised_name or ""):
        return ModelIdentification(None, SEGWAY_NINEBOT, "advertisement_name")
    return ModelIdentification(None, None, "unknown")


def identify_generation(answering_board: int) -> ModelIdentification | None:
    """Name the generation whose Bluetooth module answered the handshake.

    Only the VCU generation is told apart this way: the dashboard address is
    shared by every Xiaomi and every classic Ninebot.
    """
    if answering_board != DeviceId.VCU_BLUETOOTH:
        return None
    return ModelIdentification(VCU_GENERATION, SEGWAY_NINEBOT, GENERATION_EVIDENCE)


def uses_ninebot_word_registers(profile: ModelProfile | None) -> bool:
    """Whether a profile is polled through the Ninebot word registers."""
    return profile is not None and profile.protocol in NINEBOT_WORD_REGISTER_PROTOCOLS


def needs_login_key(profile: ModelProfile | None) -> bool:
    """Whether the scooter only lets in a host that has the key of its owner."""
    return profile is not None and profile.protocol == XIAOMI_KEY_LOGIN


def configured_model(value: str) -> str:
    """The model option as stored, with the automatic choice of older releases mapped to it."""
    return AUTO_MODEL if value in LEGACY_AUTO_MODELS else value


def effective_profile(configured_model_name: str, identification: ModelIdentification) -> ModelProfile | None:
    """Resolve explicit choice or a confidently identified automatic model."""
    automatic = configured_model(configured_model_name) == AUTO_MODEL
    chosen = identification.model if automatic else configured_model_name
    profile = PROFILES_BY_NAME.get(chosen) if chosen else None
    if identification.evidence != GENERATION_EVIDENCE:
        return profile
    # The scooter itself showed which generation it is. The registers of
    # another Ninebot family, picked by name, would stay unanswered.
    proven = PROFILES_BY_NAME[identification.model]
    contradicted = uses_ninebot_word_registers(profile) and profile.protocol != proven.protocol
    return proven if contradicted else profile


def supports_write(configured_model: str, identification: ModelIdentification, field: str) -> bool:
    """Allow only known writes, and block a positively identified model mismatch."""
    profile = effective_profile(configured_model, identification)
    return bool(
        profile is not None
        and profile.protocol == BLE129
        and field in profile.writable_settings
        and (identification.brand is None or identification.brand == profile.brand)
        and (identification.model is None or identification.model == profile.name)
    )
