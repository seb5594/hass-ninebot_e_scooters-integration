"""Setup steps for scooters that only answer the key of their owner.

The key belongs to the Xiaomi account the scooter was added with. Either the owner signs in
to that account here, or enters a key that another tool has fetched. The scooter gets to try
every key before it is stored, so a wrong PIN is noticed at the form that asked for it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.core import callback
from homeassistant.data_entry_flow import UnknownFlow
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .const import CONF_CLOUD_MODEL, CONF_LOGIN_KEY
from .helpers.compat import ConfigFlowResult, async_create_flow_background_task
from .helpers.utilities import parse_login_key
from .helpers.xiaomi_cloud import SignInLink, XiaomiAccount, XiaomiCloudError
from .models.profiles import PROFILES_BY_NAME, needs_login_key
from .models.xiaomi_products import PRODUCTS_BY_CLOUD_MODEL
from .protocols.miot.crypto import unlock_login_key
from .runtime.flow_login import KeyCheck, async_check_login_key

_LOGGER = logging.getLogger(__name__)

CONF_ACCOUNT_KEY = "account_key"
CONF_PIN = "pin"
PIN = re.compile(r"[0-9]{4,8}")

KEY_SOURCES = ("xiaomi_account", "manual_key")

# The owner may press the button in Home Assistant a little earlier than Xiaomi reports back.
SIGN_IN_GRACE = 5.0


@dataclass(slots=True)
class KeyRequest:
    """The scooter a key is wanted for, and what to do as soon as there is one."""

    address: str
    name: str
    model: str
    # Takes the model and the entry data that belong to the key, and ends the flow.
    finish: Callable[[str, dict[str, Any]], Awaitable[ConfigFlowResult]]
    cloud_model: str | None = None


class KeyLoginSteps:
    """The part of the config flow between choosing such a scooter and storing its key."""

    _key_request: KeyRequest
    _account: XiaomiAccount | None = None
    _sign_in_link: SignInLink
    _sign_in: asyncio.Task[bool] | None = None
    _protected_key: bytes
    _is_dialog_closed = False

    async def _async_ask_for_key(self, request: KeyRequest) -> ConfigFlowResult:
        """Hand the flow over to the steps below."""
        self._key_request = request
        return await self.async_step_login_key()

    async def async_step_login_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the owner choose where the key comes from."""
        return self.async_show_menu(
            step_id="login_key", menu_options=list(KEY_SOURCES),
            description_placeholders={"model": self._key_request.model},
        )

    async def async_step_xiaomi_account(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show Xiaomi's sign-in page; submitting the form tells that it has been used."""
        try:
            if user_input is None:
                return await self._async_offer_sign_in()
            return await self._async_continue_after_sign_in()
        except XiaomiCloudError as err:
            _LOGGER.warning("Could not get the key of the scooter from Xiaomi: %s", err)
            return await self.async_step_xiaomi_unreachable()

    async def async_step_xiaomi_unreachable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer another attempt, or to do without Xiaomi."""
        return self.async_show_menu(step_id="xiaomi_unreachable", menu_options=list(KEY_SOURCES))

    async def _async_offer_sign_in(self, error: str | None = None) -> ConfigFlowResult:
        """Show a new sign-in page and wait in the background until the owner has used it."""
        if self._is_dialog_closed:
            raise UnknownFlow  # It happened while the last step was still busy.
        self._forget_account()
        self._account = XiaomiAccount(async_create_clientsession(self.hass, auto_cleanup=False))
        self._sign_in_link = await self._account.async_request_link()
        self._sign_in = async_create_flow_background_task(
            self.hass, self._account.async_wait_for_owner(self._sign_in_link),
            f"ninebot_e_scooters_xiaomi_sign_in_{self.flow_id}",
        )
        return self._show_sign_in_form(error)

    def _show_sign_in_form(self, error: str | None) -> ConfigFlowResult:
        return self.async_show_form(
            step_id="xiaomi_account",
            data_schema=vol.Schema({}),
            errors={"base": error} if error else {},
            description_placeholders={
                "sign_in_url": self._sign_in_link.url, "qr_code_url": self._sign_in_link.qr_code_url},
            last_step=False,
        )

    async def _async_continue_after_sign_in(self) -> ConfigFlowResult:
        """Look the scooter up in the account, provided the owner has signed in."""
        request, account, sign_in = self._key_request, self._account, self._sign_in
        await asyncio.wait({sign_in}, timeout=SIGN_IN_GRACE)
        if not sign_in.done():
            return self._show_sign_in_form("sign_in_pending")
        if not sign_in.result():
            return await self._async_offer_sign_in("sign_in_expired")

        device = await account.async_find_device(request.address)
        key = await account.async_bluetooth_key(device) if device is not None else None
        if key is None:
            return await self._async_offer_sign_in("no_key_in_account")

        self._forget_account()
        request.cloud_model = device.cloud_model
        product = PRODUCTS_BY_CLOUD_MODEL.get(device.cloud_model)
        if product is not None and needs_login_key(PROFILES_BY_NAME[product.model]):
            # Xiaomi knows better than a choice from the list of models.
            request.model = product.model
        if key.is_pin_protected:
            self._protected_key = key.value
            return await self.async_step_scooter_pin()
        return (await self._async_finish_with(key.value)
                or await self._async_offer_sign_in("key_refused"))

    async def async_step_scooter_pin(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Unlock the key from the account with the PIN of the scooter."""
        errors: dict[str, str] = {}
        if user_input is not None:
            pin = user_input[CONF_PIN].strip()
            if not PIN.fullmatch(pin):
                errors[CONF_PIN] = "invalid_pin"
            else:
                result = await self._async_finish_with(unlock_login_key(self._protected_key, pin))
                if result is not None:
                    return result
                errors[CONF_PIN] = "pin_refused"
        return self.async_show_form(
            step_id="scooter_pin", data_schema=vol.Schema({vol.Required(CONF_PIN): str}), errors=errors,
        )

    async def async_step_manual_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Take a key that somebody fetched without Home Assistant."""
        errors: dict[str, str] = {}
        entered_key = ""
        if user_input is not None:
            entered_key = user_input[CONF_ACCOUNT_KEY]
            pin = user_input.get(CONF_PIN, "").strip()
            try:
                key = parse_login_key("".join(entered_key.split()))
            except ValueError:
                errors[CONF_ACCOUNT_KEY] = "invalid_login_key"
            if pin and not PIN.fullmatch(pin):
                errors[CONF_PIN] = "invalid_pin"
            if not errors:
                result = await self._async_finish_with(unlock_login_key(key, pin) if pin else key)
                if result is not None:
                    return result
                errors["base"] = "key_refused"
        return self.async_show_form(
            step_id="manual_key",
            data_schema=vol.Schema({
                vol.Required(CONF_ACCOUNT_KEY, default=entered_key): str,
                vol.Optional(CONF_PIN): str,
            }),
            errors=errors,
        )

    async def _async_finish_with(self, login_key: bytes) -> ConfigFlowResult | None:
        """End the flow with this key, unless the scooter refuses it.

        A scooter that cannot be reached right now has no say. Should its key be wrong, the
        first session finds out and asks for another one.
        """
        request = self._key_request
        verdict = await async_check_login_key(self.hass, request.address, request.name, login_key)
        if verdict is KeyCheck.REFUSED:
            return None
        credentials: dict[str, Any] = {CONF_LOGIN_KEY: login_key.hex(), "paired": True}
        if request.cloud_model:
            credentials[CONF_CLOUD_MODEL] = request.cloud_model
        return await request.finish(request.model, credentials)

    def _forget_account(self) -> None:
        """Stop waiting for the owner and drop what the account has handed out."""
        if self._sign_in is not None:
            self._sign_in.cancel()
            self._sign_in = None
        if self._account is not None:
            self._account.close()
            self._account = None

    @callback
    def async_remove(self) -> None:
        """Leave nothing behind when the dialog is finished or closed."""
        self._is_dialog_closed = True
        self._forget_account()
        super().async_remove()
