import asyncio
from collections.abc import Sequence

from photo_album_organizer.storage.android_documents import AndroidDocumentsBridge
from photo_album_organizer.storage.contracts import AlbumDocument


class PyjniusAndroidDocumentsBridge(AndroidDocumentsBridge):
    """SAF bridge that intentionally imports Android classes only on Android."""

    def __init__(self, activity) -> None:
        self._activity = activity

    async def list_documents(self, tree_uri: str) -> Sequence[AlbumDocument]:
        return await asyncio.to_thread(self._list_documents_sync, tree_uri)

    async def open_bytes(self, document_uri: str) -> bytes:
        return await asyncio.to_thread(self._open_bytes_sync, document_uri)

    async def rename(self, document_uri: str, new_name: str) -> AlbumDocument:
        return await asyncio.to_thread(self._rename_sync, document_uri, new_name)

    async def delete(self, document_uri: str) -> None:
        await asyncio.to_thread(self._delete_sync, document_uri)

    def _list_documents_sync(self, tree_uri: str) -> tuple[AlbumDocument, ...]:
        DocumentFile, Uri = self._android_classes()
        tree = DocumentFile.fromTreeUri(self._activity, Uri.parse(tree_uri))
        if tree is None or not tree.isDirectory():
            raise FileNotFoundError(tree_uri)
        documents: list[AlbumDocument] = []
        for child in tree.listFiles():
            if child.isFile() and child.getUri() is not None:
                documents.append(
                    AlbumDocument(
                        str(child.getUri().toString()),
                        str(child.getName() or ""),
                        int(child.length()),
                    )
                )
        return tuple(documents)

    def _open_bytes_sync(self, document_uri: str) -> bytes:
        _, Uri = self._android_classes()
        resolver = self._activity.getContentResolver()
        stream = resolver.openInputStream(Uri.parse(document_uri))
        if stream is None:
            raise FileNotFoundError(document_uri)
        try:
            values = bytearray()
            buffer = bytearray(64 * 1024)
            while True:
                count = int(stream.read(buffer))
                if count < 0:
                    break
                values.extend(buffer[:count])
            return bytes(values)
        finally:
            stream.close()

    def _rename_sync(self, document_uri: str, new_name: str) -> AlbumDocument:
        DocumentFile, Uri = self._android_classes()
        document = DocumentFile.fromSingleUri(self._activity, Uri.parse(document_uri))
        if document is None or not document.renameTo(new_name):
            raise OSError("The SAF provider did not allow display-name changes.")
        return AlbumDocument(str(document.getUri().toString()), str(document.getName()))

    def _delete_sync(self, document_uri: str) -> None:
        DocumentFile, Uri = self._android_classes()
        document = DocumentFile.fromSingleUri(self._activity, Uri.parse(document_uri))
        if document is None or not document.delete():
            raise OSError("The SAF provider did not delete the document.")

    @staticmethod
    def _android_classes():
        from jnius import autoclass

        return (
            autoclass("androidx.documentfile.provider.DocumentFile"),
            autoclass("android.net.Uri"),
        )

    @staticmethod
    def persist_tree_grant(activity, tree_uri: str) -> None:
        """Call this after the ACTION_OPEN_DOCUMENT_TREE result is accepted."""
        from jnius import autoclass

        Uri = autoclass("android.net.Uri")
        Intent = autoclass("android.content.Intent")
        flags = Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
        activity.getContentResolver().takePersistableUriPermission(Uri.parse(tree_uri), flags)


def request_tree_uri(activity, callback) -> None:
    """Launch the system SAF picker and pass its persisted tree URI to callback."""
    from android.activity import bind, unbind
    from jnius import autoclass

    Intent = autoclass("android.content.Intent")
    request_code = 0x5041

    def result_handler(code: int, result_code: int, data) -> None:
        if code != request_code:
            return
        unbind(on_activity_result=result_handler)
        if result_code != -1 or data is None or data.getData() is None:
            return
        tree_uri = str(data.getData().toString())
        PyjniusAndroidDocumentsBridge.persist_tree_grant(activity, tree_uri)
        callback(tree_uri)

    bind(on_activity_result=result_handler)
    intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
    intent.addFlags(
        Intent.FLAG_GRANT_READ_URI_PERMISSION
        | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
        | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
        | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION
    )
    activity.startActivityForResult(intent, request_code)


def settings_path() -> str:
    from kivy.app import App

    return f"{App.get_running_app().user_data_dir}/settings.json"
