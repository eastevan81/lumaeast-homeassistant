"""LumaEast: notes from Home Assistant on the TV's Home screen."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import LumaEastClient
from .const import CONF_KEY

PLATFORMS = [Platform.NOTIFY]

type LumaEastConfigEntry = ConfigEntry[LumaEastClient]


async def async_setup_entry(hass: HomeAssistant, entry: LumaEastConfigEntry) -> bool:
    """Set up a paired TV."""
    entry.runtime_data = LumaEastClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_KEY],
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    return True


async def _options_changed(hass: HomeAssistant, entry: LumaEastConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: LumaEastConfigEntry) -> bool:
    """Remove a TV."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
