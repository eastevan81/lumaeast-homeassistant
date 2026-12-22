"""The TV's notes as a to-do list: read them, and delete or tick them off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import LumaEastError
from .const import DOMAIN
from .coordinator import LumaEastConfigEntry, LumaEastCoordinator
from .entity import device_info, note_error


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LumaEastConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One list per TV."""
    async_add_entities([LumaEastNotes(entry)])


def _item(note: dict[str, Any]) -> TodoItem:
    """A note as Home Assistant shows it: who sent it below, and until when it stays."""
    expires = note.get("expires")
    return TodoItem(
        uid=str(note["id"]),
        summary=str(note.get("text", "")).strip(),
        status=TodoItemStatus.NEEDS_ACTION,
        description=note.get("from") or None,
        due=dt_util.as_local(dt_util.utc_from_timestamp(expires)) if expires else None,
    )


class LumaEastNotes(CoordinatorEntity[LumaEastCoordinator], TodoListEntity):
    """Every note on the TV."""

    _attr_has_entity_name = True
    _attr_translation_key = "notes"
    # The last two only let the list show who sent a note and when it goes: Home Assistant
    # sends them along when a note is ticked off, and refuses that without them.
    _attr_supported_features = (
        TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATETIME_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, entry: LumaEastConfigEntry) -> None:
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_notes"
        self._attr_device_info = device_info(entry)

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """The notes, in the TV's order."""
        if self.coordinator.data is None:
            return None
        return [_item(note) for note in self.coordinator.data]

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Deleted here, gone on the TV."""
        try:
            await self.coordinator.delete([int(uid) for uid in uids])
        except LumaEastError as error:
            raise HomeAssistantError(note_error(error)) from error

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Ticked off means done: the note goes. Its text stays as it was written."""
        if item.status == TodoItemStatus.COMPLETED and item.uid:
            await self.async_delete_todo_items([item.uid])
            return
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="notes_not_edited"
        )
