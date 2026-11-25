import io

from PIL import Image

from photo_album_organizer.media.thumbnails import ThumbnailService
from photo_album_organizer.storage.memory import MemoryAlbumStorage


def image_bytes(width: int = 40, height: int = 20) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (width, height), "red").save(output, "PNG")
    return output.getvalue()


async def test_thumbnail_service_decodes_bounded_image_and_caches():
    storage = MemoryAlbumStorage({"photo.png": image_bytes(40, 20), "corrupt.jpg": b"nope"})
    service = ThumbnailService(storage, max_cache_items=2, max_concurrent_decodes=1)
    document = (await storage.list_documents())[0]
    first = await service.load(document.document_id, max_size=(10, 10))
    second = await service.load(document.document_id, max_size=(10, 10))
    assert first is second
    assert first is not None
    assert (first.width, first.height) == (10, 5)
    assert service.cache_count == 1
    large = await service.load(document.document_id, max_size=(30, 30))
    assert large is not first
    assert (large.width, large.height) == (30, 15)
    assert service.cache_count == 2
    corrupt = (await storage.list_documents())[1]
    assert await service.load(corrupt.document_id) is None
    service.close()
