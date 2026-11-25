import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SETTINGS_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class AppSettings:
    schema_version: int = SETTINGS_SCHEMA_VERSION
    last_album_reference: str = ""
    last_album_platform: str = ""


class SettingsError(Exception):
    pass


class SettingsService:
    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path) if path else self._default_path()

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            raw: Any = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise SettingsError("Settings root must be a JSON object.")
            legacy_folder = raw.get("LastFolderPath")
            if isinstance(legacy_folder, str) and legacy_folder:
                settings = AppSettings(
                    last_album_reference=legacy_folder,
                    last_album_platform="windows",
                )
                self.save(settings)
                return settings
            version = raw.get("schema_version")
            if version != SETTINGS_SCHEMA_VERSION:
                raise SettingsError(
                    f"Unsupported settings schema version: {version!r}."
                )
            return AppSettings(
                schema_version=SETTINGS_SCHEMA_VERSION,
                last_album_reference=str(raw.get("last_album_reference", "")),
                last_album_platform=str(raw.get("last_album_platform", "")),
            )
        except (OSError, json.JSONDecodeError, SettingsError):
            raise

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.path)

    @staticmethod
    def _default_path() -> Path:
        if os.name == "nt":
            base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        else:
            base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        return base / "PhotoAlbumOrganizer" / "settings.json"
