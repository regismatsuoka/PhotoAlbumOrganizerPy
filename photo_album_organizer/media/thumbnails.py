import asyncio
import io
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Lock

from PIL import Image, ImageOps

from photo_album_organizer.storage.contracts import AlbumStorage


@dataclass(frozen=True, slots=True)
class Thumbnail:
    document_id: str
    width: int
    height: int
    png_bytes: bytes


class LruThumbnailCache:
    def __init__(self, max_items: int = 300) -> None:
        if max_items < 1:
            raise ValueError("Thumbnail cache must hold at least one item.")
        self._max_items = max_items
        self._items: OrderedDict[str, Thumbnail] = OrderedDict()
        self._lock = Lock()

    def get(self, document_id: str) -> Thumbnail | None:
        with self._lock:
            thumbnail = self._items.pop(document_id, None)
            if thumbnail is not None:
                self._items[document_id] = thumbnail
            return thumbnail

    def set(self, document_id: str, thumbnail: Thumbnail) -> None:
        with self._lock:
            self._items.pop(document_id, None)
            self._items[document_id] = thumbnail
            while len(self._items) > self._max_items:
                self._items.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._items)


class ThumbnailService:
    def __init__(
        self,
        storage: AlbumStorage,
        *,
        max_cache_items: int = 300,
        max_concurrent_decodes: int = 4,
    ) -> None:
        self._storage = storage
        self._cache = LruThumbnailCache(max_cache_items)
        self._semaphore = asyncio.Semaphore(max_concurrent_decodes)
        self._executor = ThreadPoolExecutor(
            max_workers=max_concurrent_decodes,
            thread_name_prefix="photo-thumbnail",
        )

    async def load(
        self,
        document_id: str,
        *,
        max_size: tuple[int, int] = (250, 250),
    ) -> Thumbnail | None:
        cache_key = f"{document_id}|{max_size[0]}x{max_size[1]}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        async with self._semaphore:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached
            source = await self._storage.open_bytes(document_id)
            loop = asyncio.get_running_loop()
            thumbnail = await loop.run_in_executor(
                self._executor,
                self._decode,
                document_id,
                source,
                max_size,
            )
            if thumbnail is not None:
                self._cache.set(cache_key, thumbnail)
            return thumbnail

    @staticmethod
    def _decode(
        document_id: str,
        source: bytes,
        max_size: tuple[int, int],
    ) -> Thumbnail | None:
        try:
            with Image.open(io.BytesIO(source)) as image:
                oriented = ImageOps.exif_transpose(image)
                oriented.thumbnail(max_size)
                if oriented.mode not in {"RGB", "RGBA"}:
                    oriented = oriented.convert("RGB")
                output = io.BytesIO()
                oriented.save(output, format="PNG")
                return Thumbnail(document_id, oriented.width, oriented.height, output.getvalue())
        except (OSError, ValueError):
            return None

    @property
    def cache_count(self) -> int:
        return self._cache.count

    def clear(self) -> None:
        self._cache.clear()

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
