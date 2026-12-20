"""The TV as a notify entity: Send a notification message puts a note on its Home screen."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LumaEastConfigEntry
from .api import InvalidKey, LumaEastClient, LumaEastError
from .const import (
    CONF_HOURS,
    CONF_POPUP,
    CONF_SENDER,
    DEFAULT_HOURS,
    DEFAULT_POPUP,
    DEFAULT_SENDER,
    DOMAIN,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LumaEastConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One notify entity per TV, and the Send note action with every choice."""
    async_add_entities([LumaEastNotify(entry)])
    entity_platform.async_get_current_platform().async_register_entity_service(
        "send_note",
        {
            vol.Required("message"): cv.string,
            vol.Optional("sender"): cv.string,
            vol.Optional("popup"): cv.boolean,
            vol.Optional("hours"): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
            vol.Optional("keep"): cv.boolean,
        },
        "async_send_note",
    )


class LumaEastNotify(NotifyEntity):
    """Notes on the TV."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(self, entry: LumaEastConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = entry.unique_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            name=entry.title,
            manufacturer="LumaEast",
            model="webOS launcher",
        )

    @property
    def _client(self) -> LumaEastClient:
        return self._entry.runtime_data

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """The title, when given, names the sender; else the one set in the options."""
        options = self._entry.options
        await self.async_send_note(
            message=message,
            sender=title or options.get(CONF_SENDER, DEFAULT_SENDER),
            popup=options.get(CONF_POPUP, DEFAULT_POPUP),
            hours=options.get(CONF_HOURS, DEFAULT_HOURS),
        )

    async def async_send_note(
        self,
        message: str,
        sender: str | None = None,
        popup: bool | None = None,
        hours: int | None = None,
        keep: bool = False,
    ) -> None:
        """Send note, with each choice for this note only."""
        options = self._entry.options
        try:
            await self._client.send_note(
                message,
                sender if sender is not None else options.get(CONF_SENDER, DEFAULT_SENDER),
                popup=popup if popup is not None else options.get(CONF_POPUP, DEFAULT_POPUP),
                hours=hours or options.get(CONF_HOURS, DEFAULT_HOURS),
                keep=keep,
            )
        except InvalidKey as error:
            raise HomeAssistantError(
                "The TV no longer knows Home Assistant. Remove LumaEast and add it again."
            ) from error
        except LumaEastError as error:
            raise HomeAssistantError(
                f"The note could not be sent. Is the TV on, with its phone link on? ({error})"
            ) from error
