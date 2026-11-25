import asyncio
import os
from datetime import UTC, datetime
from pathlib import Path

from photo_album_organizer.domain.errors import (
    ConflictError,
    TransientStorageError,
)
from photo_album_organizer.domain.errors import PermissionError as AlbumPermissionError
from photo_album_organizer.storage.contracts import (
    AlbumDocument,
    AlbumStorage,
    ChangeListener,
    StorageCapabilities,
)
from photo_album_organizer.storage.observer import PollingChangeObservation


class WindowsFilesystemStorage(AlbumStorage):
    def __init__(
        self,
        folder: str | os.PathLike[str],
        *,
        poll_interval_seconds: float = 2.0,
        max_rename_retries: int = 5,
        retry_delay_seconds: float = 0.12,
    ) -> None:
        self.folder = Path(folder)
        self._poll_interval_seconds = poll_interval_seconds
        self._max_rename_retries = max_rename_retries
        self._retry_delay_seconds = retry_delay_seconds

    @property
    def capabilities(self) -> StorageCapabilities:
        return StorageCapabilities(
            rename=True,
            delete=True,
            recycle=os.name == "nt",
            watch=True,
            manual_refresh_required=False,
            collision_check=True,
            case_insensitive_names=os.name == "nt",
            deletion_label=(
                "Send to Windows Recycle Bin"
                if os.name == "nt"
                else "Delete permanently"
            ),
        )

    async def list_documents(self) -> tuple[AlbumDocument, ...]:
        if not self.folder.is_dir():
            return ()

        def scan() -> tuple[AlbumDocument, ...]:
            supported = {".jpg", ".jpeg", ".png"}
            documents: list[AlbumDocument] = []
            with os.scandir(self.folder) as entries:
                for entry in entries:
                    if (
                        Path(entry.name).suffix.casefold() in supported
                        and entry.is_file(follow_symlinks=False)
                    ):
                        documents.append(AlbumDocument(str(entry.path), entry.name))
            return tuple(documents)

        return await asyncio.to_thread(scan)

    async def open_bytes(self, document_id: str) -> bytes:
        path = self._validated_path(document_id)
        try:
            return await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError:
            raise
        except PermissionError as error:
            raise AlbumPermissionError(str(error)) from error

    async def rename(self, document_id: str, new_name: str) -> AlbumDocument:
        source = self._validated_path(document_id)
        destination = self.folder / new_name
        self._validate_child(destination)
        if source.resolve(strict=False) == destination.resolve(strict=False):
            return self._document(source)
        if destination.exists():
            raise ConflictError(f"Já existe um arquivo com o nome '{new_name}'.")
        last_error: OSError | None = None
        for attempt in range(1, self._max_rename_retries + 1):
            try:
                await asyncio.to_thread(source.rename, destination)
                return self._document(destination)
            except PermissionError as error:
                raise AlbumPermissionError(str(error)) from error
            except FileNotFoundError:
                raise
            except OSError as error:
                last_error = error
                if attempt < self._max_rename_retries:
                    await asyncio.sleep(self._retry_delay_seconds * attempt)
        raise TransientStorageError(str(last_error or "Rename failed after retries."))

    async def delete(self, document_id: str) -> None:
        path = self._validated_path(document_id)
        if not path.exists():
            raise FileNotFoundError(path)
        if os.name == "nt" and self.capabilities.recycle:
            await asyncio.to_thread(self._send_to_recycle_bin, path)
            return
        await asyncio.to_thread(path.unlink)

    def observe(self, listener: ChangeListener) -> PollingChangeObservation:
        return PollingChangeObservation(self, listener, self._poll_interval_seconds)

    def _validated_path(self, document_id: str) -> Path:
        path = Path(document_id)
        self._validate_child(path)
        return path

    def _validate_child(self, path: Path) -> None:
        try:
            path.resolve(strict=False).relative_to(self.folder.resolve())
        except ValueError as error:
            raise ValueError("Document is outside the selected album folder.") from error

    @staticmethod
    def _document(path: Path) -> AlbumDocument:
        stat = path.stat()
        return AlbumDocument(
            str(path),
            path.name,
            stat.st_size,
            datetime.fromtimestamp(stat.st_mtime, UTC),
        )

    @staticmethod
    def _send_to_recycle_bin(path: Path) -> None:
        import ctypes
        from ctypes import wintypes

        file_operation_remove = 0x0003
        file_operation_no_confirmation = 0x0010
        file_operation_allow_undo = 0x0040
        file_operation_silent = 0x0004
        flags = (
            file_operation_no_confirmation
            | file_operation_allow_undo
            | file_operation_silent
        )

        class ShellFileOperation(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("operation", wintypes.UINT),
                ("from_", wintypes.LPCWSTR),
                ("to", wintypes.LPCWSTR),
                ("flags", wintypes.WORD),
                ("any_operations_aborted", wintypes.BOOL),
                ("name_mappings", wintypes.LPVOID),
                ("progress_title", wintypes.LPCWSTR),
            ]

        operation = ShellFileOperation(
            None,
            file_operation_remove,
            f"{path.resolve()}\0",
            None,
            flags,
            False,
            None,
            None,
        )
        ole32 = ctypes.WinDLL("ole32")
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        co_initialize = ole32.CoInitializeEx
        co_initialize.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        co_initialize.restype = ctypes.c_long
        initialized = co_initialize(None, 0)
        if initialized not in {0, 1}:
            raise OSError(
                f"Windows COM initialization failed with code {initialized:#x}."
            )
        try:
            file_operation = shell32.SHFileOperationW
            file_operation.argtypes = [ctypes.POINTER(ShellFileOperation)]
            file_operation.restype = ctypes.c_int
            result = file_operation(ctypes.byref(operation))
            if result != 0 or operation.any_operations_aborted:
                raise OSError(f"Windows recycle operation failed with code {result}.")
        finally:
            ole32.CoUninitialize()
