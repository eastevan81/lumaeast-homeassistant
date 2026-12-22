"""Reads the TV's notes every now and then."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import InvalidKey, LumaEastClient, LumaEastError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

type LumaEastConfigEntry = ConfigEntry[LumaEastCoordinator]


class LumaEastCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """The notes on one TV, newest state first from the TV itself."""

    config_entry: LumaEastConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: LumaEastConfigEntry, client: LumaEastClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.client = client
        self._cancel_soon = None

    async def _async_update_data(self) -> list[dict[str, Any]]:
        try:
            return await self.client.notes()
        except InvalidKey as error:
            raise ConfigEntryAuthFailed("The TV no longer knows Home Assistant") from error
        except LumaEastError as error:
            raise UpdateFailed(str(error)) from error

    async def delete(self, ids: list[int]) -> None:
        """Deletes notes on the TV, and here at once."""
        await self.client.delete_notes(ids)
        self.async_set_updated_data(
            [note for note in self.data or [] if note["id"] not in ids]
        )

    @callback
    def refresh_soon(self) -> None:
        """The TV needs a moment to put a new note on its list."""
        self.cancel_soon()

        async def refresh(_now) -> None:
            self._cancel_soon = None
            await self.async_refresh()

        self._cancel_soon = async_call_later(self.hass, 2, refresh)

    @callback
    def cancel_soon(self) -> None:
        """No refresh is waiting anymore."""
        if self._cancel_soon:
            self._cancel_soon()
            self._cancel_soon = None
