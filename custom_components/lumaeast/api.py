"""Talks to the LumaEast launcher on the TV, over the home network."""

from __future__ import annotations

import asyncio
from typing import Any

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
    """The TV no longer knows this connection: add it again."""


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

    async def _post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        try:
            async with asyncio.timeout(10):
                async with self._session.post(f"{self._base}{path}", json=body) as response:
                    try:
                        data = await response.json(content_type=None)
                    except (aiohttp.ContentTypeError, ValueError):
                        data = {}
                    return response.status, data if isinstance(data, dict) else {}
        except (aiohttp.ClientError, TimeoutError, OSError) as error:
            raise CannotConnect(str(error)) from error

    async def start_pairing(self) -> None:
        """Shows a six-digit code on the TV."""
        status, _ = await self._post("/pair/start", {})
        # 429: a code was asked for a moment ago and is still showing.
        if status not in (200, 429):
            raise CannotConnect(f"HTTP {status}")

    async def finish_pairing(self, code: str) -> dict[str, Any]:
        """Swaps the code for this TV's key and id."""
        status, data = await self._post("/pair/finish", {"code": code})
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
        status, data = await self._post(
            f"/{self.key}/notify",
            {"text": text, "from": sender, "alert": popup, "hours": hours, "pinned": keep},
        )
        if status == 202:
            return
        if status == 404:
            raise InvalidKey
        raise LumaEastError(data.get("error") or f"HTTP {status}")
