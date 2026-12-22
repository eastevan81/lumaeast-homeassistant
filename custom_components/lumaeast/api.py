"""Talks to the LumaEast launcher on the TV, over the home network."""

from __future__ import annotations

import asyncio
from typing import Any, NoReturn

import aiohttp


class LumaEastError(Exception):
    """Something went wrong talking to the TV."""


class CannotConnect(LumaEastError):
    """The TV did not answer: off, or the phone link is switched off."""


class InvalidCode(LumaEastError):
    """The code typed does not match the one on the TV."""


class CodeExpired(LumaEastError):
    """The code on the TV ran out or was used: start again."""


class InvalidKey(LumaEastError):
    """The TV no longer knows this connection: connect it again."""


class SwitchedOff(LumaEastError):
    """Home Assistant is switched off in LumaEast; the key is still right."""


class TooOld(LumaEastError):
    """This LumaEast cannot list its notes yet."""


class LumaEastClient:
    """One TV."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, key: str = "") -> None:
        self._session = session
        self.host = host
        self.port = port
        self.key = key

    @property
    def _base(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"http://{host}:{self.port}"

    async def _request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[int, dict[str, Any]]:
        try:
            async with asyncio.timeout(10):
                async with self._session.request(
                    method, f"{self._base}{path}", json=body
                ) as response:
                    try:
                        data = await response.json(content_type=None)
                    except (aiohttp.ContentTypeError, ValueError):
                        data = {}
                    return response.status, data if isinstance(data, dict) else {}
        except (aiohttp.ClientError, TimeoutError, OSError) as error:
            raise CannotConnect(str(error)) from error

    async def start_pairing(self) -> None:
        """Shows a six-digit code on the TV."""
        status, _ = await self._request("POST", "/pair/start", {})
        # 429: a code was asked for a moment ago and is still showing.
        if status not in (200, 429):
            raise CannotConnect(f"HTTP {status}")

    async def finish_pairing(self, code: str) -> dict[str, Any]:
        """Swaps the code for this TV's key and id."""
        status, data = await self._request("POST", "/pair/finish", {"code": code})
        if status == 200 and data.get("key") and data.get("id"):
            self.key = data["key"]
            return data
        if status == 403:
            raise InvalidCode
        if status == 410:
            raise CodeExpired
        raise CannotConnect(f"HTTP {status}")

    async def send_note(
        self,
        text: str,
        sender: str = "",
        *,
        popup: bool = True,
        hours: int = 24,
        keep: bool = False,
    ) -> None:
        """A note on the TV's Home screen, shown large for a moment with popup."""
        status, data = await self._request(
            "POST",
            f"/{self.key}/notify",
            {"text": text, "from": sender, "alert": popup, "hours": hours, "pinned": keep},
        )
        if status == 202:
            return
        self._refused(status, data)

    async def notes(self) -> list[dict[str, Any]]:
        """Every note on the TV, in the order it shows them."""
        status, data = await self._request("GET", f"/{self.key}/notes")
        if status == 200 and isinstance(data.get("notes"), list):
            return [note for note in data["notes"] if isinstance(note, dict) and "id" in note]
        if status == 404 and await self._knows_key():
            raise TooOld("Update LumaEast on the TV to 3.28.0 or newer to see its notes here.")
        self._refused(status, data)

    async def delete_notes(self, ids: list[int]) -> None:
        """Removes these notes from the TV."""
        status, data = await self._request("POST", f"/{self.key}/delete", {"ids": ids})
        if status != 202:
            self._refused(status, data)

    async def _knows_key(self) -> bool:
        """Whether an older LumaEast, without the list, still takes this key for notes."""
        status, _ = await self._request("GET", f"/{self.key}/notify")
        return status == 405

    @staticmethod
    def _refused(status: int, data: dict[str, Any]) -> NoReturn:
        if status == 404:
            raise InvalidKey("The TV does not know this key")
        if status == 409:
            raise SwitchedOff("Home Assistant is switched off on the TV")
        raise LumaEastError(data.get("error") or f"HTTP {status}")
