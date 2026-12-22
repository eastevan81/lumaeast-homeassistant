"""What the TV's entities share."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .api import InvalidKey, LumaEastError, SwitchedOff, TooOld
from .const import DOMAIN


def device_info(entry: ConfigEntry) -> DeviceInfo:
    """The TV."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
        name=entry.title,
        manufacturer="LumaEast",
        model="webOS launcher",
    )


def note_error(error: LumaEastError) -> str:
    """What went wrong, and what to do about it."""
    if isinstance(error, SwitchedOff):
        return (
            "Home Assistant is switched off on the TV. Turn it on in LumaEast: "
            "Settings › System › Phone & web settings › Home Assistant."
        )
    if isinstance(error, InvalidKey):
        return "The TV no longer knows Home Assistant. Connect it again under Devices & services."
    if isinstance(error, TooOld):
        return str(error)
    return f"The TV could not be reached. Is it on, with its phone link on? ({error})"
