from abc import ABC, abstractmethod
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AlbumDocument:
    document_id: str
    name: str
    size: int | None = None
    modified_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class StorageCapabilities:
    read: bool = True
    rename: bool = False
    delete: bool = False
    recycle: bool = False
    watch: bool = False
    manual_refresh_required: bool = True
    collision_check: bool = False
    case_insensitive_names: bool = True
    deletion_label: str = "Delete permanently"


@dataclass(frozen=True, slots=True)
class ChangeEvent:
    kind: str
    document_id: str | None = None
    old_name: str | None = None
    new_name: str | None = None


class ChangeListener(Protocol):
    def __call__(self, event: ChangeEvent) -> None: ...


class AlbumStorage(ABC):
    @property
    @abstractmethod
    def capabilities(self) -> StorageCapabilities: ...

    @abstractmethod
    async def list_documents(self) -> tuple[AlbumDocument, ...]: ...

    @abstractmethod
    async def open_bytes(self, document_id: str) -> bytes: ...

    @abstractmethod
    async def rename(self, document_id: str, new_name: str) -> AlbumDocument: ...

    @abstractmethod
    async def delete(self, document_id: str) -> None: ...

    def observe(self, listener: ChangeListener) -> AbstractAsyncContextManager[None]:
        from photo_album_organizer.storage.observer import NoopChangeObservation

        return NoopChangeObservation()

    async def exists_named(self, name: str) -> bool:
        documents = await self.list_documents()
        if self.capabilities.case_insensitive_names:
            target = name.casefold()
            return any(document.name.casefold() == target for document in documents)
        return any(document.name == name for document in documents)
