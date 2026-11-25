import asyncio
from contextlib import AbstractAsyncContextManager
from typing import TYPE_CHECKING

from photo_album_organizer.storage.contracts import ChangeEvent, ChangeListener

if TYPE_CHECKING:
    from photo_album_organizer.storage.contracts import AlbumStorage


class NoopChangeObservation(AbstractAsyncContextManager[None]):
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


class PollingChangeObservation(AbstractAsyncContextManager[None]):
    def __init__(
        self,
        storage: "AlbumStorage",
        listener: ChangeListener,
        interval_seconds: float = 2.0,
    ) -> None:
        self._storage = storage
        self._listener = listener
        self._interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._snapshot: dict[str, str] = {}

    async def __aenter__(self) -> None:
        self._snapshot = await self._read_snapshot()
        self._task = asyncio.create_task(self._poll())
        return None

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    async def _read_snapshot(self) -> dict[str, str]:
        return {
            document.document_id: document.name
            for document in await self._storage.list_documents()
        }

    async def _poll(self) -> None:
        while True:
            await asyncio.sleep(self._interval_seconds)
            try:
                current = await self._read_snapshot()
            except (OSError, PermissionError):
                continue
            if current != self._snapshot:
                self._listener(ChangeEvent("changed"))
                self._snapshot = current
