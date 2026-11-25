import asyncio
from dataclasses import dataclass, replace

from photo_album_organizer.domain.errors import ConflictError, UnsupportedOperationError
from photo_album_organizer.storage.contracts import (
    AlbumDocument,
    AlbumStorage,
    ChangeEvent,
    ChangeListener,
    StorageCapabilities,
)
from photo_album_organizer.storage.observer import PollingChangeObservation


@dataclass
class _MemoryFile:
    document: AlbumDocument
    content: bytes


class MemoryAlbumStorage(AlbumStorage):
    def __init__(self, files: dict[str, bytes] | None = None) -> None:
        self._files = {
            f"memory:{index}": _MemoryFile(
                AlbumDocument(f"memory:{index}", name, len(content)),
                content,
            )
            for index, (name, content) in enumerate((files or {}).items())
        }
        self._listeners: list[ChangeListener] = []
        self._next_id = len(self._files)
        self.deleted: list[str] = []
        self.rename_failures: dict[str, Exception] = {}

    @property
    def capabilities(self) -> StorageCapabilities:
        return StorageCapabilities(
            rename=True,
            delete=True,
            watch=True,
            manual_refresh_required=False,
            collision_check=True,
            case_insensitive_names=True,
            deletion_label="Delete permanently (test storage)",
        )

    async def list_documents(self) -> tuple[AlbumDocument, ...]:
        return tuple(item.document for item in self._files.values())

    async def open_bytes(self, document_id: str) -> bytes:
        try:
            return self._files[document_id].content
        except KeyError as error:
            raise FileNotFoundError(document_id) from error

    async def rename(self, document_id: str, new_name: str) -> AlbumDocument:
        failure = self.rename_failures.get(document_id)
        if failure is not None:
            raise failure
        try:
            item = self._files[document_id]
        except KeyError as error:
            raise FileNotFoundError(document_id) from error
        if any(
            other_id != document_id and other.document.name.casefold() == new_name.casefold()
            for other_id, other in self._files.items()
        ):
            raise ConflictError(f"Já existe um arquivo com o nome '{new_name}'.")
        updated = replace(item.document, name=new_name)
        self._files[document_id] = replace(item, document=updated)
        self._notify(ChangeEvent("renamed", document_id, item.document.name, new_name))
        return updated

    async def delete(self, document_id: str) -> None:
        item = self._files.pop(document_id, None)
        if item is None:
            raise FileNotFoundError(document_id)
        self.deleted.append(item.document.name)
        self._notify(ChangeEvent("deleted", document_id, old_name=item.document.name))

    async def add(self, name: str, content: bytes) -> AlbumDocument:
        if await self.exists_named(name):
            raise ConflictError(f"Já existe um arquivo com o nome '{name}'.")
        document_id = f"memory:{self._next_id}"
        self._next_id += 1
        document = AlbumDocument(document_id, name, len(content))
        self._files[document_id] = _MemoryFile(document, content)
        self._notify(ChangeEvent("created", document_id, new_name=name))
        return document

    def observe(self, listener: ChangeListener) -> PollingChangeObservation:
        if not self.capabilities.watch:
            raise UnsupportedOperationError("Este armazenamento não suporta observação.")
        self._listeners.append(listener)
        return PollingChangeObservation(self, listener, interval_seconds=0.01)

    def _notify(self, event: ChangeEvent) -> None:
        for listener in tuple(self._listeners):
            listener(event)

    async def wait_for_observers(self) -> None:
        await asyncio.sleep(0)
