"""Populate isolated coordinator AST harnesses with their protocol imports.

Production code imports these names at module scope. Older tests compile a
single coordinator method without its surrounding imports; keep the harnesses
representative of the actual module after protocol constants are named.
"""

import importlib.util
from pathlib import Path
import sys


PACKET_MODULE_NAME = "isolated_ninebot_packet_test_scope"
if PACKET_MODULE_NAME not in sys.modules:
    packet_path = Path(__file__).resolve().parents[2] / "custom_components/ninebot_e_scooters/protocols/ninebot/packet.py"
    spec = importlib.util.spec_from_file_location(PACKET_MODULE_NAME, packet_path)
    packet = importlib.util.module_from_spec(spec)
    sys.modules[PACKET_MODULE_NAME] = packet
    spec.loader.exec_module(packet)
else:
    packet = sys.modules[PACKET_MODULE_NAME]

GATT_MODULE_NAME = "isolated_ninebot_gatt_test_scope"
if GATT_MODULE_NAME not in sys.modules:
    gatt_path = Path(__file__).resolve().parents[2] / "custom_components/ninebot_e_scooters/protocols/gatt.py"
    spec = importlib.util.spec_from_file_location(GATT_MODULE_NAME, gatt_path)
    gatt = importlib.util.module_from_spec(spec)
    sys.modules[GATT_MODULE_NAME] = gatt
    spec.loader.exec_module(gatt)
else:
    gatt = sys.modules[GATT_MODULE_NAME]

UTILITIES_MODULE_NAME = "isolated_ninebot_utilities_test_scope"
if UTILITIES_MODULE_NAME not in sys.modules:
    utilities_path = Path(__file__).resolve().parents[2] / "custom_components/ninebot_e_scooters/helpers/utilities.py"
    spec = importlib.util.spec_from_file_location(UTILITIES_MODULE_NAME, utilities_path)
    utilities = importlib.util.module_from_spec(spec)
    sys.modules[UTILITIES_MODULE_NAME] = utilities
    spec.loader.exec_module(utilities)
else:
    utilities = sys.modules[UTILITIES_MODULE_NAME]

NOTICES_MODULE_NAME = "isolated_ninebot_notices_test_scope"
if NOTICES_MODULE_NAME not in sys.modules:
    notices_path = Path(__file__).resolve().parents[2] / "custom_components/ninebot_e_scooters/helpers/notices.py"
    spec = importlib.util.spec_from_file_location(NOTICES_MODULE_NAME, notices_path)
    notices = importlib.util.module_from_spec(spec)
    sys.modules[NOTICES_MODULE_NAME] = notices
    spec.loader.exec_module(notices)
else:
    notices = sys.modules[NOTICES_MODULE_NAME]


PROTOCOL_SYMBOLS = (
    "BLE129_APP_KEY_LENGTH",
    "BLE129_INIT_REPLY_LENGTH",
    "CMD_WRITE",
    "CMD_WRITE_NO_REPLY",
    "DeviceId",
    "ENCRYPTED_FRAME_OVERHEAD",
    "FrameOffset",
    "LegacyM365Reply",
    "PairingStatus",
    "RegisterReadSize",
    "Xiaomi1sBmsRegister",
    "Xiaomi1sDashboardRegister",
    "Xiaomi1sEscRegister",
    "Xiaomi1sFastTelemetry",
    "XIAOMI1S_BMS_REPLY_IDS",
    "XIAOMI1S_CONTROLLER_REPLY_IDS",
    "XIAOMI1S_KNOWN_LOCK_BYTES",
)


UTC = utilities.UTC  # datetime.UTC needs Python 3.11


def add_utility_symbols(namespace: dict) -> dict:
    """Provide the Python-version helpers that production modules import."""
    namespace.setdefault("TIMEOUT_ERRORS", utilities.TIMEOUT_ERRORS)
    namespace.setdefault("async_timeout", utilities.timeout)
    namespace.setdefault("UTC", utilities.UTC)
    namespace.setdefault("notice_text", notices.notice_text)
    namespace.setdefault("power_button_image", notices.power_button_image)
    return namespace


def add_protocol_symbols(namespace: dict, packet_module=packet) -> dict:
    """Provide the real packet module names to a standalone method harness."""
    add_utility_symbols(namespace)
    for name in PROTOCOL_SYMBOLS:
        namespace.setdefault(name, getattr(packet_module, name))
    namespace.setdefault("NINEBOT_HEADER", packet_module.HEADER)
    namespace.setdefault("find_uart_characteristics", gatt.find_uart_characteristics)
    namespace.setdefault("describe_characteristics", gatt.describe_characteristics)
    return namespace
