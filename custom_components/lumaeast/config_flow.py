"""Adding a TV: found by itself on the network (or typed in), then a code shown on the TV."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

try:
    from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
except ImportError:  # Home Assistant before 2025.1
    from homeassistant.components.zeroconf import ZeroconfServiceInfo

from .api import CannotConnect, CodeExpired, InvalidCode, LumaEastClient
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

    def _client(self) -> LumaEastClient:
        return LumaEastClient(async_get_clientsession(self.hass), self._host, self._port)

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
            self._host = user_input[CONF_HOST].strip()
            self._port = user_input.get(CONF_PORT, DEFAULT_PORT)
            try:
                await self._client().start_pairing()
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_pair(started=True)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=self._host): str,
                    vol.Optional(CONF_PORT, default=self._port): int,
                }
            ),
            errors=errors,
        )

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


class LumaEastOptionsFlow(OptionsFlow):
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
