from photo_album_organizer.application.album_service import PHOTO_PAGE_SIZE, AlbumService
from photo_album_organizer.storage.memory import MemoryAlbumStorage


async def test_ten_thousand_photos_scan_filter_and_page():
    files = {
        f"2024{month:02d}01_LOCAL_PERSON_TAG_{index:06d}.jpg": b"x"
        for index in range(1, 10_001)
        for month in [index % 12 + 1]
    }
    storage = MemoryAlbumStorage(files)
    service = AlbumService(storage)
    snapshot = await service.refresh()
    assert len(snapshot.photos) == 10_000
    first = service.page(page_index=0)
    last = service.page(page_index=99)
    assert len(first.items) == PHOTO_PAGE_SIZE
    assert len(last.items) == PHOTO_PAGE_SIZE
    assert first.total_items == 10_000
    assert not last.has_next
