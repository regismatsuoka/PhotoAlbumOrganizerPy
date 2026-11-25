import json

import pytest

from photo_album_organizer.application.settings_service import (
    AppSettings,
    SettingsError,
    SettingsService,
)
from photo_album_organizer.application.user_profile_service import UserProfileService


def test_settings_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    service = SettingsService(path)
    expected = AppSettings(last_album_reference="content://tree", last_album_platform="android")
    service.save(expected)
    assert service.load() == expected


def test_settings_reject_malformed_schema(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"schema_version":999}', encoding="utf-8")
    with pytest.raises(SettingsError):
        SettingsService(path).load()


def test_settings_migrate_csharp_last_folder(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        '{"LastFolderPath":"G:\\\\Meu Drive\\\\ALBUM_DA_FAMILIA\\\\FOTOS"}',
        encoding="utf-8",
    )
    settings = SettingsService(path).load()
    assert settings.last_album_platform == "windows"
    assert settings.last_album_reference == r"G:\Meu Drive\ALBUM_DA_FAMILIA\FOTOS"
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 1


def test_profiles_keep_identification_gate(tmp_path):
    path = tmp_path / "profiles.json"
    path.write_text(
        json.dumps([{"login_name": "REGIS", "display_name": "Regis"}]),
        encoding="utf-8",
    )
    profiles = UserProfileService(path).load()
    assert not profiles[0].is_identified
    assert profiles[1].is_identified


def test_packaged_profiles_include_existing_avatar_images():
    profiles = UserProfileService().load()
    assert [profile.login_name for profile in profiles] == [
        "IDENTIFIQUE-SE",
        "SAYTRON",
        "XUXU",
        "PIPICO",
    ]
    for profile in profiles[1:]:
        assert profile.avatar_asset is not None
        assert __import__("pathlib").Path(profile.avatar_asset).is_file()
