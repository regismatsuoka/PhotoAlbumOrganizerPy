import json
from dataclasses import dataclass
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class UserProfile:
    login_name: str
    display_name: str
    avatar_asset: str | None = None

    @property
    def is_identified(self) -> bool:
        return self.login_name != "IDENTIFIQUE-SE"


class UserProfileService:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None

    def load(self) -> tuple[UserProfile, ...]:
        profiles = [UserProfile("IDENTIFIQUE-SE", "IDENTIFIQUE-SE")]
        base_dir: Traversable | Path | None
        if self.path is not None:
            if not self.path.exists():
                return tuple(profiles)
            source = self.path.read_text(encoding="utf-8")
            base_dir = self.path.parent
        else:
            package = resources.files("photo_album_organizer.assets")
            profile_file = package / "profiles.json"
            if not profile_file.is_file():
                return tuple(profiles)
            source = profile_file.read_text(encoding="utf-8")
            base_dir = package
        raw: Any = json.loads(source)
        if isinstance(raw, dict):
            raw = [
                {"login_name": login, "avatar_asset": data_uri}
                for login, data_uri in raw.items()
            ]
        if not isinstance(raw, list):
            raise ValueError("Profiles root must be a JSON array or object.")
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("Each profile must be a JSON object.")
            login = str(item.get("login_name", "")).strip()
            display = str(item.get("display_name", login)).strip()
            avatar = item.get("avatar_asset")
            if not login or avatar is not None and not isinstance(avatar, str):
                raise ValueError("Profile login/avatar is invalid.")
            if avatar and not avatar.startswith("data:") and base_dir is not None:
                avatar_path = base_dir / avatar
                avatar = str(avatar_path)
            profiles.append(UserProfile(login, display, avatar))
        return tuple(profiles)
