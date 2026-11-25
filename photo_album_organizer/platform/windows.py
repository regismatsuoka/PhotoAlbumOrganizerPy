from photo_album_organizer.application.settings_service import SettingsService
from photo_album_organizer.storage.windows_filesystem import WindowsFilesystemStorage


def create_storage(folder_path: str) -> WindowsFilesystemStorage:
    return WindowsFilesystemStorage(folder_path)


def settings_service() -> SettingsService:
    return SettingsService()
