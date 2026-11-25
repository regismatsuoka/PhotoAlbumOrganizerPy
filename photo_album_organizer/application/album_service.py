import asyncio
from dataclasses import dataclass
from pathlib import PurePath

from photo_album_organizer.domain.filename_codec import SUPPORTED_EXTENSIONS, parse_filename
from photo_album_organizer.domain.metadata import PhotoMetadata
from photo_album_organizer.domain.search import (
    PhotoSearchCriteria,
    distinct_keywords,
    distinct_locations,
    distinct_people,
    search_photos,
)
from photo_album_organizer.storage.contracts import AlbumStorage, ChangeListener

PHOTO_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class AlbumSnapshot:
    photos: tuple[PhotoMetadata, ...]
    locations: tuple[str, ...]
    people: tuple[str, ...]
    keywords: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PhotoPage:
    items: tuple[PhotoMetadata, ...]
    page_index: int
    page_count: int
    total_items: int

    @property
    def has_previous(self) -> bool:
        return self.page_index > 0

    @property
    def has_next(self) -> bool:
        return self.page_index + 1 < self.page_count


class AlbumService:
    def __init__(self, storage: AlbumStorage) -> None:
        self.storage = storage
        self._photos: tuple[PhotoMetadata, ...] = ()

    async def refresh(self) -> AlbumSnapshot:
        documents = await self.storage.list_documents()
        photos = [
            parse_filename(document.name).with_document(document.document_id, document.name)
            for document in documents
            if PurePath(document.name).suffix.casefold() in SUPPORTED_EXTENSIONS
        ]
        photos.sort(
            key=lambda photo: (
                photo.photo_date is not None,
                photo.photo_date or photo.photo_date,
            ),
            reverse=True,
        )
        self._photos = tuple(photos)
        return self.snapshot()

    def snapshot(self) -> AlbumSnapshot:
        return AlbumSnapshot(
            self._photos,
            distinct_locations(self._photos),
            distinct_people(self._photos),
            distinct_keywords(self._photos),
        )

    def page(
        self,
        criteria: PhotoSearchCriteria | None = None,
        page_index: int = 0,
    ) -> PhotoPage:
        criteria = criteria or PhotoSearchCriteria()
        filtered = search_photos(self._photos, criteria)
        page_count = max(1, (len(filtered) + PHOTO_PAGE_SIZE - 1) // PHOTO_PAGE_SIZE)
        bounded_index = min(max(page_index, 0), page_count - 1)
        start = bounded_index * PHOTO_PAGE_SIZE
        return PhotoPage(
            filtered[start : start + PHOTO_PAGE_SIZE],
            bounded_index,
            page_count,
            len(filtered),
        )

    def observe(self, listener: ChangeListener):
        return self.storage.observe(listener)

    async def debounce_refresh(
        self,
        changed: asyncio.Event,
        on_refreshed,
        delay_seconds: float = 0.25,
    ) -> None:
        while True:
            await changed.wait()
            changed.clear()
            await asyncio.sleep(delay_seconds)
            if changed.is_set():
                changed.clear()
            snapshot = await self.refresh()
            on_refreshed(snapshot)
