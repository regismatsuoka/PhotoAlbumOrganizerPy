from collections.abc import Sequence
from typing import Protocol

from photo_album_organizer.storage.contracts import (
    AlbumDocument,
    AlbumStorage,
    ChangeListener,
    StorageCapabilities,
)
from photo_album_organizer.storage.observer import NoopChangeObservation, PollingChangeObservation


class AndroidDocumentsBridge(Protocol):
    async def list_documents(self, tree_uri: str) -> Sequence[AlbumDocument]: ...

    async def open_bytes(self, document_uri: str) -> bytes: ...

    async def rename(self, document_uri: str, new_name: str) -> AlbumDocument: ...

    async def delete(self, document_uri: str) -> None: ...


class AndroidDocumentsStorage(AlbumStorage):
    def __init__(
        self,
        tree_uri: str,
        bridge: AndroidDocumentsBridge,
        *,
        can_watch: bool = False,
        poll_interval_seconds: float = 5.0,
    ) -> None:
        if not tree_uri.strip():
            raise ValueError("A persisted SAF tree URI is required.")
        self.tree_uri = tree_uri
        self._bridge = bridge
        self._can_watch = can_watch
        self._poll_interval_seconds = poll_interval_seconds

    @property
    def capabilities(self) -> StorageCapabilities:
        return StorageCapabilities(
            rename=True,
            delete=True,
            recycle=False,
            watch=self._can_watch,
            manual_refresh_required=True,
            collision_check=True,
            case_insensitive_names=False,
            deletion_label="Delete permanently from this provider",
        )

    async def list_documents(self) -> tuple[AlbumDocument, ...]:
        documents = await self._bridge.list_documents(self.tree_uri)
        return tuple(
            document
            for document in documents
            if any(
                document.name.casefold().endswith(extension)
                for extension in (".jpg", ".jpeg", ".png")
            )
        )

    async def open_bytes(self, document_id: str) -> bytes:
        return await self._bridge.open_bytes(document_id)

    async def rename(self, document_id: str, new_name: str) -> AlbumDocument:
        if await self.exists_named(new_name):
            from photo_album_organizer.domain.errors import ConflictError

            raise ConflictError(f"Já existe um arquivo com o nome '{new_name}'.")
        return await self._bridge.rename(document_id, new_name)

    async def delete(self, document_id: str) -> None:
        await self._bridge.delete(document_id)

    def observe(self, listener: ChangeListener):
        if not self._can_watch:
            return NoopChangeObservation()
        return PollingChangeObservation(self, listener, self._poll_interval_seconds)
