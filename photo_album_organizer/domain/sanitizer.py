import re
import unicodedata
from collections.abc import Iterable

EMPTY_LOCATION_TOKEN = "SEM-LOCAL"
EMPTY_PEOPLE_TOKEN = "SEM-PESSOAS"
EMPTY_KEYWORDS_TOKEN = "SEM-TAGS"

_NON_ALPHANUMERIC = re.compile(r"[^A-Z0-9-]+")
_MULTIPLE_HYPHENS = re.compile(r"-{2,}")


def remove_diacritics(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    return unicodedata.normalize(
        "NFC",
        "".join(character for character in normalized if not unicodedata.combining(character)),
    )


def sanitize_segment(value: str | None, fallback_token: str) -> str:
    if value is None or not value.strip():
        return fallback_token

    normalized = remove_diacritics(value.strip()).upper()
    normalized = normalized.replace("_", "-").replace(" ", "-")
    normalized = _NON_ALPHANUMERIC.sub("-", normalized)
    normalized = _MULTIPLE_HYPHENS.sub("-", normalized).strip("-")
    return normalized or fallback_token


def sanitize_tag_list(tags: Iterable[str] | None, fallback_token: str) -> str:
    if tags is None:
        return fallback_token

    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        value = sanitize_segment(tag, "")
        key = value.casefold()
        if value and key not in seen:
            cleaned.append(value)
            seen.add(key)

    return "-".join(cleaned) if cleaned else fallback_token
