from photo_album_organizer.storage.android_documents import AndroidDocumentsStorage
from photo_album_organizer.storage.contracts import AlbumDocument


class FakeBridge:
    def __init__(self) -> None:
        self.files = {
            "content://tree/1": AlbumDocument("content://tree/1", "photo.JPG"),
            "content://tree/2": AlbumDocument("content://tree/2", "notes.txt"),
        }
        self.deleted: list[str] = []

    async def list_documents(self, tree_uri: str):
        assert tree_uri == "content://tree"
        return tuple(self.files.values())

    async def open_bytes(self, document_uri: str) -> bytes:
        return b"content"

    async def rename(self, document_uri: str, new_name: str):
        old = self.files[document_uri]
        updated = AlbumDocument(old.document_id, new_name)
        self.files[document_uri] = updated
        return updated

    async def delete(self, document_uri: str) -> None:
        self.files.pop(document_uri)
        self.deleted.append(document_uri)


async def test_android_storage_filters_images_and_reports_permanent_delete():
    bridge = FakeBridge()
    storage = AndroidDocumentsStorage("content://tree", bridge)
    documents = await storage.list_documents()
    assert [document.name for document in documents] == ["photo.JPG"]
    assert storage.capabilities.recycle is False
    assert "permanently" in storage.capabilities.deletion_label
    await storage.delete("content://tree/1")
    assert bridge.deleted == ["content://tree/1"]


async def test_android_storage_rename_is_opaque_document_identity():
    bridge = FakeBridge()
    storage = AndroidDocumentsStorage("content://tree", bridge)
    updated = await storage.rename("content://tree/1", "renamed.jpg")
    assert updated.document_id == "content://tree/1"
    assert updated.name == "renamed.jpg"
