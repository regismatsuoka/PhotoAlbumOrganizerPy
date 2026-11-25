import os
from pathlib import Path

from photo_album_organizer.storage.windows_filesystem import WindowsFilesystemStorage


async def test_windows_storage_enumerates_supported_files_only(tmp_path: Path):
    (tmp_path / "photo.JPG").write_bytes(b"jpg")
    (tmp_path / "photo.png").write_bytes(b"png")
    (tmp_path / "ignore.txt").write_bytes(b"text")
    storage = WindowsFilesystemStorage(tmp_path)
    documents = await storage.list_documents()
    assert {document.name for document in documents} == {"photo.JPG", "photo.png"}


async def test_windows_storage_renames_without_changing_bytes(tmp_path: Path):
    path = tmp_path / "old.jpg"
    path.write_bytes(b"content")
    storage = WindowsFilesystemStorage(tmp_path)
    updated = await storage.rename(str(path), "new.jpg")
    assert updated.name == "new.jpg"
    assert not path.exists()
    assert (tmp_path / "new.jpg").read_bytes() == b"content"


async def test_windows_listing_does_not_require_size_metadata(tmp_path: Path, monkeypatch):
    (tmp_path / "photo.jpg").write_bytes(b"content")
    storage = WindowsFilesystemStorage(tmp_path)
    monkeypatch.setattr(storage, "_document", lambda _path: (_ for _ in ()).throw(AssertionError()))
    assert (await storage.list_documents())[0].size is None


async def test_windows_recycle_api_is_bound_and_moves_file(tmp_path: Path):
    if os.name != "nt":
        return
    path = tmp_path / "delete-to-recycle-bin.jpg"
    path.write_bytes(b"delete me")
    storage = WindowsFilesystemStorage(tmp_path)
    await storage.delete(str(path))
    assert not path.exists()
