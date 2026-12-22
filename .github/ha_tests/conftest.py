"""Fixtures that boot a real Home Assistant core around the integration.

The shared engine plugin makes custom_components discoverable. Only Bluetooth
hardware, the frontend and the web server are replaced here. Both doubles copy the
signatures of the installed Home Assistant, so a keyword the running release does
not know fails here exactly as it would on a user's installation.
"""

from contextlib import ExitStack
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import create_autospec, patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.components import bluetooth  # noqa: E402
from homeassistant.components.frontend import add_extra_js_url  # noqa: E402
from homeassistant.components.http import HomeAssistantHTTP  # noqa: E402
from homeassistant.config_entries import ConfigEntryState  # noqa: E402

from real_scooter import ADDRESS, NAME  # noqa: E402

# The simulated scooter lives with the regular suite.
sys.path.append(str(Path(__file__).parents[1] / "tests"))

BLUETOOTH_FUNCTIONS = (
    "async_register_callback",
    "async_discovered_service_info",
    "async_last_service_info",
    "async_ble_device_from_address",
    "async_request_active_scan",
    "async_clear_advertisement_history",
    "async_address_reachability_diagnostics",
)


@pytest.fixture(autouse=True)
def http(hass):
    """A web server that only checks the calls made against it."""
    hass.http = create_autospec(HomeAssistantHTTP, instance=True)
    return hass.http


@pytest.fixture(autouse=True)
def frontend_modules():
    """Record the extra JavaScript module instead of running the frontend setup."""
    with patch("custom_components.ninebot_e_scooters.add_extra_js_url", autospec=add_extra_js_url) as double:
        yield double


@pytest.fixture
def scooter_advertisement():
    """What Home Assistant's Bluetooth stack reports for a nearby scooter."""
    return SimpleNamespace(
        address=ADDRESS, name=NAME, service_uuids=[], connectable=True, device=None, time=0.0,
    )


@pytest.fixture(autouse=True)
def bluetooth_api(scooter_advertisement):
    """Replace the Bluetooth API by signature-checked doubles, as far as it exists."""
    with ExitStack() as stack:
        doubles = {
            name: stack.enter_context(patch.object(bluetooth, name, autospec=True))
            for name in BLUETOOTH_FUNCTIONS
            if hasattr(bluetooth, name)
        }
        doubles["async_discovered_service_info"].return_value = [scooter_advertisement]
        doubles["async_last_service_info"].return_value = None
        doubles["async_ble_device_from_address"].return_value = None
        yield SimpleNamespace(**doubles)


@pytest.fixture(autouse=True)
async def unload_entries(hass, bluetooth_api):
    """Every test leaves without a scooter, so it also shows that unloading works.

    The hass fixture would unload what is left as well, but from 2026.12 on too late:
    parts of Home Assistant that unloading needs have been reset by then.
    """
    yield
    for entry in hass.config_entries.async_entries():
        # A test that replaced the setup by a double has nothing to unload.
        if entry.state is ConfigEntryState.LOADED and hasattr(entry, "runtime_data"):
            assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture(autouse=True)
def nothing_to_report(caplog):
    """Home Assistant asks users to report outdated calls; they should never have to."""
    yield
    logged = [*caplog.get_records("setup"), *caplog.get_records("call")]
    assert not [record.getMessage() for record in logged if "Detected that" in record.getMessage()]
