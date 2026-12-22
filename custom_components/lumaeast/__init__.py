"""LumaEast: notes on the TV's Home screen, sent, read and deleted from Home Assistant."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import LumaEastClient
from .const import CONF_KEY
from .coordinator import LumaEastConfigEntry, LumaEastCoordinator

PLATFORMS = [Platform.NOTIFY, Platform.TODO]


async def async_setup_entry(hass: HomeAssistant, entry: LumaEastConfigEntry) -> bool:
    """Set up a paired TV."""
    coordinator = LumaEastCoordinator(
        hass,
        entry,
        LumaEastClient(
            async_get_clientsession(hass),
            entry.data[CONF_HOST],
            entry.data[CONF_PORT],
            entry.data[CONF_KEY],
        ),
    )
    entry.runtime_data = coordinator
    entry.async_on_unload(coordinator.cancel_soon)
    # A TV that is off is normal: the list waits for it, and everything else is ready.
    await coordinator.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LumaEastConfigEntry) -> bool:
    """Remove a TV."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
