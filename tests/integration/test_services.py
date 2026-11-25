from datetime import date

import pytest

from photo_album_organizer.application.album_service import AlbumService
from photo_album_organizer.application.editor_service import (
    EditorService,
    MutationStatus,
)
from photo_album_organizer.domain.errors import ConflictError
from photo_album_organizer.domain.rename_plan import MetadataDraft
from photo_album_organizer.domain.search import PhotoSearchCriteria
from photo_album_organizer.storage.memory import MemoryAlbumStorage


async def test_album_refresh_sort_filter_and_paging():
    storage = MemoryAlbumStorage(
        {
            "20240101_LOCAL_PERSON_TAG_000001.jpg": b"one",
            "20240103_LOCAL_PERSON_TAG_000003.png": b"three",
            "not-compliant.jpeg": b"legacy",
            "notes.txt": b"ignored",
        }
    )
    service = AlbumService(storage)
    snapshot = await service.refresh()
    assert len(snapshot.photos) == 3
    assert snapshot.photos[0].photo_date == date(2024, 1, 3)
    page = service.page(PhotoSearchCriteria(only_non_compliant=True))
    assert [photo.file_name for photo in page.items] == ["not-compliant.jpeg"]


async def test_editor_reports_partial_success_and_continues():
    storage = MemoryAlbumStorage(
        {
            "20240101_LOCAL_A_TAG_000001.jpg": b"a",
            "20240102_LOCAL_B_TAG_000002.jpg": b"b",
        }
    )
    album = AlbumService(storage)
    snapshot = await album.refresh()
    editor = EditorService(storage)
    plan = await editor.plan(
        snapshot.photos,
        MetadataDraft("20250101", date(2025, 1, 1), "LOCAL", ("PERSON",), ("TAG",)),
        "USER",
        date(2026, 11, 25),
        batch=True,
    )
    storage.rename_failures[plan.steps[1].source_id] = OSError("provider busy")
    result = await editor.apply(plan)
    assert result.succeeded == 1
    assert result.failed == 1
    assert {outcome.status for outcome in result.outcomes} == {
        MutationStatus.SUCCESS,
        MutationStatus.FAILED,
    }


async def test_editor_plan_rejects_collision_before_mutation():
    storage = MemoryAlbumStorage(
        {
            "20240101_LOCAL_PERSON_TAG_000001.jpg": b"a",
            "20240202_LOCAL_PERSON_TAG_000001_USER_20261125.jpg": b"existing",
        }
    )
    album = AlbumService(storage)
    source = next(
        photo
        for photo in (await album.refresh()).photos
        if photo.file_name.startswith("20240101")
    )
    editor = EditorService(storage)
    with pytest.raises(ConflictError):
        await editor.plan(
            [source],
            MetadataDraft(
                "20240202",
                date(2024, 2, 2),
                "LOCAL",
                ("PERSON",),
                ("TAG",),
            ),
            "USER",
            date(2026, 11, 25),
            batch=False,
        )
    assert len(await storage.list_documents()) == 2


async def test_delete_reports_capability_semantics():
    storage = MemoryAlbumStorage({"photo.jpg": b"photo"})
    album = AlbumService(storage)
    photo = (await album.refresh()).photos[0]
    result = await EditorService(storage).delete([photo])
    assert result.succeeded == 1
    assert storage.deleted == ["photo.jpg"]
    assert not await storage.list_documents()
