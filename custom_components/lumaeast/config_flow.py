"""Adding a TV: found by itself on the network (or typed in), then a code shown on the TV."""

from __future__ import annotations

from collections.abc import Mapping
import socket
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import (
    CannotConnect,
    CodeExpired,
    InvalidCode,
    InvalidKey,
    LumaEastClient,
    LumaEastError,
    SwitchedOff,
    TooOld,
)
from .const import (
    CONF_CODE,
    CONF_HOURS,
    CONF_KEY,
    CONF_POPUP,
    CONF_SENDER,
    DEFAULT_HOURS,
    DEFAULT_POPUP,
    DEFAULT_PORT,
    DEFAULT_SENDER,
    DOMAIN,
)


class LumaEastConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pairs Home Assistant with LumaEast on a TV."""

    VERSION = 1

    def __init__(self) -> None:
        self._host = ""
        self._port = DEFAULT_PORT
        self._discovered = False

    def _client(self, key: str = "") -> LumaEastClient:
        return LumaEastClient(async_get_clientsession(self.hass), self._host, self._port, key)

    async def _address(self, host: str) -> str | None:
        """The TV answers only to its address, so a name typed in is looked up first."""
        host = host.strip().removeprefix("http://").split("/")[0].split(":")[0]
        try:
            found = await self.hass.loop.getaddrinfo(host, None, family=socket.AF_INET)
        except (OSError, UnicodeError):
            return None
        return found[0][4][0] if host and found else None

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """The TV announced itself."""
        device_id = discovery_info.properties.get("id")
        if not device_id:
            return self.async_abort(reason="not_lumaeast")
        await self.async_set_unique_id(device_id)
        # A paired TV that got a new address keeps working.
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: discovery_info.host, CONF_PORT: discovery_info.port}
        )
        self._host = discovery_info.host
        self._port = discovery_info.port or DEFAULT_PORT
        self._discovered = True
        self.context["title_placeholders"] = {"name": "LumaEast"}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask before showing a code on the TV."""
        if user_input is not None:
            return await self.async_step_pair()
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm", description_placeholders={"host": self._host}
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Typed in by hand, when the TV was not found."""
        errors: dict[str, str] = {}
        if user_input is not None:
            address = await self._address(user_input[CONF_HOST])
            self._port = user_input.get(CONF_PORT, DEFAULT_PORT)
            if address is None:
                errors[CONF_HOST] = "unknown_host"
            else:
                self._host = address
                try:
                    await self._client().start_pairing()
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                else:
                    return await self.async_step_pair(started=True)
        return self._address_form("user", errors, user_input)

    def _address_form(
        self, step: str, errors: dict[str, str], typed: dict[str, Any] | None
    ) -> ConfigFlowResult:
        host = typed[CONF_HOST] if typed else self._host
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=host): str,
                    vol.Optional(CONF_PORT, default=self._port): int,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The TV has another address: the same connection, found there."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is None:
            self._host = entry.data[CONF_HOST]
            self._port = entry.data[CONF_PORT]
        else:
            address = await self._address(user_input[CONF_HOST])
            self._port = user_input.get(CONF_PORT, DEFAULT_PORT)
            if address is None:
                errors[CONF_HOST] = "unknown_host"
            else:
                self._host = address
                try:
                    await self._client(entry.data[CONF_KEY]).notes()
                except InvalidKey:
                    errors["base"] = "other_tv"
                except (SwitchedOff, TooOld):
                    # It knows the key, so it is this TV.
                    pass
                except LumaEastError:
                    errors["base"] = "cannot_connect"
                if not errors:
                    return self.async_update_reload_and_abort(
                        entry, data_updates={CONF_HOST: self._host, CONF_PORT: self._port}
                    )
        return self._address_form("reconfigure", errors, user_input)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The TV no longer knows the key."""
        self._host = entry_data[CONF_HOST]
        self._port = entry_data[CONF_PORT]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask before showing a new code on the TV."""
        if user_input is not None:
            return await self.async_step_pair()
        return self.async_show_form(step_id="reauth_confirm")

    async def async_step_pair(
        self, user_input: dict[str, Any] | None = None, started: bool = False
    ) -> ConfigFlowResult:
        """The code shown on the TV."""
        errors: dict[str, str] = {}
        client = self._client()
        if user_input is None and not started:
            try:
                await client.start_pairing()
            except CannotConnect:
                return self.async_abort(reason="cannot_connect")
        elif user_input is not None:
            code = "".join(ch for ch in user_input[CONF_CODE] if ch.isdigit())
            try:
                answer = await client.finish_pairing(code)
            except InvalidCode:
                errors["base"] = "invalid_code"
            except CodeExpired:
                # A new code appears on the TV.
                try:
                    await client.start_pairing()
                except CannotConnect:
                    return self.async_abort(reason="cannot_connect")
                errors["base"] = "code_expired"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(answer["id"])
                data = {
                    CONF_HOST: self._host,
                    CONF_PORT: self._port,
                    CONF_KEY: answer["key"],
                }
                if self.source == SOURCE_REAUTH:
                    self._abort_if_unique_id_mismatch(reason="other_tv")
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data_updates=data
                    )
                self._abort_if_unique_id_configured(updates=data)
                return self.async_create_entry(title=answer.get("name") or "LumaEast", data=data)
        return self.async_show_form(
            step_id="pair",
            data_schema=vol.Schema({vol.Required(CONF_CODE): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        """Sender name and how notes show."""
        return LumaEastOptionsFlow()


class LumaEastOptionsFlow(OptionsFlowWithReload):
    """Who notes come from, whether they pop up, how long they stay."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_SENDER, default=options.get(CONF_SENDER, DEFAULT_SENDER)
                    ): str,
                    vol.Optional(
                        CONF_POPUP, default=options.get(CONF_POPUP, DEFAULT_POPUP)
                    ): bool,
                    vol.Optional(
                        CONF_HOURS, default=options.get(CONF_HOURS, DEFAULT_HOURS)
                    ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
                }
            ),
        )
