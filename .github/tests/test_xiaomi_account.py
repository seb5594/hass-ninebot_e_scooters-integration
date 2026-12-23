"""Signing in to a Xiaomi account and reading the key of a scooter from it."""

import asyncio
import logging

import pytest

from custom_components.ninebot_e_scooters.helpers import xiaomi_cloud
from custom_components.ninebot_e_scooters.helpers.xiaomi_cloud import (
    AccountDevice,
    AccountKey,
    XiaomiAccount,
    XiaomiCloudError,
)
from xiaomi_cloud_simulator import (
    ADDRESS,
    DEVICE_ID,
    QR_CODE,
    SECRET,
    SIGN_IN_PAGE,
    TOKEN,
    XiaomiServers,
)

ACCOUNT_KEY = "0f" * 32


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr(xiaomi_cloud, "POLL_PAUSE", 0)


async def signed_in(servers: XiaomiServers) -> XiaomiAccount:
    servers.has_owner_agreed = True
    account = XiaomiAccount(servers)
    assert await account.async_wait_for_owner(await account.async_request_link())
    return account


def test_the_key_of_the_scooter_is_found_by_its_bluetooth_address():
    async def check():
        servers = XiaomiServers(region="sg", address=ADDRESS.lower(), account_key=ACCOUNT_KEY)
        account = await signed_in(servers)
        device = await account.async_find_device(ADDRESS)
        assert device == AccountDevice(DEVICE_ID, "dreame.scooter.p2301", "sg")
        assert await account.async_bluetooth_key(device) == AccountKey(bytes.fromhex(ACCOUNT_KEY), True)
        assert [region for region, _path in servers.calls] == ["de", "sg", "sg", "sg", "sg"]
        account.close()
        assert servers.is_closed
    asyncio.run(check())


@pytest.mark.parametrize("region", xiaomi_cloud.REGIONS)
def test_every_region_is_searched(region):
    async def check():
        account = await signed_in(XiaomiServers(region=region))
        assert (await account.async_find_device(ADDRESS)).region == region
    asyncio.run(check())


def test_an_unprotected_key_is_reported_as_such():
    async def check():
        account = await signed_in(XiaomiServers(account_key=ACCOUNT_KEY, encrypt_type=0))
        key = await account.async_bluetooth_key(await account.async_find_device(ADDRESS))
        assert not key.is_pin_protected
    asyncio.run(check())


def test_the_link_is_shown_while_the_owner_has_not_agreed_yet():
    async def check():
        servers = XiaomiServers()
        servers.failing_polls = 2
        account = XiaomiAccount(servers)
        link = await account.async_request_link()
        assert (link.url, link.qr_code_url, link.lifetime) == (SIGN_IN_PAGE, QR_CODE, 300)

        waiting = asyncio.create_task(account.async_wait_for_owner(link))
        while servers.polls < 5:
            await asyncio.sleep(0)
        assert not waiting.done(), "neither a dropout nor a slow owner ends the waiting"
        servers.has_owner_agreed = True
        assert await waiting is True
    asyncio.run(check())


def test_an_unused_link_expires():
    async def check():
        servers = XiaomiServers(link_lifetime=0.01)
        account = XiaomiAccount(servers)
        assert await account.async_wait_for_owner(await account.async_request_link()) is False
        with pytest.raises(XiaomiCloudError, match="nobody has signed in"):
            await account.async_bluetooth_key(AccountDevice(DEVICE_ID, "dreame.scooter.p2301", "de"))
    asyncio.run(check())


@pytest.mark.parametrize("silent_regions, is_found", [
    pytest.param(("de",), True, id="another-region-answers"),
    pytest.param(tuple(region for region in xiaomi_cloud.REGIONS if region != "de"), False, id="not-in-this-one"),
])
def test_a_silent_region_does_not_end_the_search(silent_regions, is_found):
    async def check():
        servers = XiaomiServers(region="us", silent_regions=silent_regions)
        account = await signed_in(servers)
        assert (await account.async_find_device(ADDRESS) is not None) is is_found
    asyncio.run(check())


def test_without_any_answer_the_scooter_is_not_called_unknown():
    async def check():
        account = await signed_in(XiaomiServers(silent_regions=xiaomi_cloud.REGIONS))
        with pytest.raises(XiaomiCloudError, match="no region answered"):
            await account.async_find_device(ADDRESS)
    asyncio.run(check())


@pytest.mark.parametrize("account_key", [None, "", "0f" * 16, "not a key"])
def test_an_account_without_a_usable_key(account_key):
    async def check():
        account = await signed_in(XiaomiServers(account_key=account_key))
        assert await account.async_find_device("00:00:00:00:00:00") is None
        assert await account.async_bluetooth_key(await account.async_find_device(ADDRESS)) is None
    asyncio.run(check())


@pytest.mark.parametrize("answer", ["<html>maintenance</html>", '&&&START&&&{"code": 70016}', "[]"])
def test_an_unknown_answer_is_no_sign_in_page(answer, monkeypatch):
    async def check():
        account = XiaomiAccount(XiaomiServers())

        async def request(*_args, **_options):
            return answer, None
        monkeypatch.setattr(account, "_async_request", request)
        with pytest.raises(XiaomiCloudError, match="sign-in page"):
            await account.async_request_link()
    asyncio.run(check())


def test_nothing_secret_reaches_the_log(caplog):
    caplog.set_level(logging.DEBUG)

    async def check():
        servers = XiaomiServers(account_key=ACCOUNT_KEY, silent_regions=("de",), region="us")
        servers.failing_polls = 1
        account = await signed_in(servers)
        device = await account.async_find_device(ADDRESS)
        key = await account.async_bluetooth_key(device)
        logging.getLogger().debug("%s %s %s", device, key, account._session)
        with pytest.raises(XiaomiCloudError) as error:
            await account._async_devices("de")
        assert error.value.__cause__ is None and error.value.__suppress_context__
        logging.getLogger().debug("%s", error.value)
    asyncio.run(check())
    assert "Skipping a region" in caplog.text
    for secret in (SECRET, TOKEN, ACCOUNT_KEY, DEVICE_ID, "ticket=", bytes.fromhex(ACCOUNT_KEY).hex()):
        assert secret not in caplog.text
