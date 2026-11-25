import re
from datetime import date

from photo_album_organizer.domain.errors import ValidationError
from photo_album_organizer.domain.metadata import PhotoMetadata
from photo_album_organizer.domain.sanitizer import (
    EMPTY_KEYWORDS_TOKEN,
    EMPTY_LOCATION_TOKEN,
    EMPTY_PEOPLE_TOKEN,
    sanitize_segment,
    sanitize_tag_list,
)

FILENAME_PATTERN = re.compile(
    r"^(?P<data>[^_]+)_(?P<local>[^_]+)_(?P<pessoas>[^_]+)_"
    r"(?P<keywords>[^_]+)(?:_(?P<seq>[^_]+))?"
    r"(?:_(?P<identified_by>[^_]+)_(?P<identification_date>\d{8}))?"
    r"\.(?P<ext>jpg|jpeg|png)$",
    re.IGNORECASE,
)
SUPPORTED_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png"})
_ASCII_DIGITS = re.compile(r"^[0-9]+$")


def _basename(document_reference: str) -> str:
    return document_reference.replace("\\", "/").rsplit("/", 1)[-1]


def _extension(file_name: str) -> str:
    dot = file_name.rfind(".")
    return file_name[dot + 1 :] if dot >= 0 else ""


def _is_ascii_digits(value: str) -> bool:
    return bool(value) and bool(_ASCII_DIGITS.fullmatch(value))


def _parse_complete_date(token: str) -> date | None:
    if not _is_ascii_digits(token):
        return None
    try:
        return date(int(token[:4]), int(token[4:6]), int(token[6:8]))
    except (ValueError, IndexError):
        return None


def is_valid_date_token(date_token: str | None) -> bool:
    if not date_token or len(date_token) != 8:
        return False
    normalized = date_token.upper()
    year, month, day = normalized[:4], normalized[4:6], normalized[6:8]

    year_valid = year == "AAAA" or (_is_ascii_digits(year) and 1 <= int(year) <= 9999)
    month_valid = month == "MM" or (_is_ascii_digits(month) and 1 <= int(month) <= 12)
    day_valid = day == "DD" or (_is_ascii_digits(day) and 0 <= int(day) <= 31)
    if not (year_valid and month_valid and day_valid):
        return False
    if not _is_ascii_digits(normalized):
        return True
    return int(day) == 0 or _parse_complete_date(normalized) is not None


def _split_tags(raw: str, empty_token: str) -> tuple[str, ...]:
    if not raw.strip() or raw.casefold() == empty_token.casefold():
        return ()
    values: list[str] = []
    seen: set[str] = set()
    for item in raw.split("-"):
        stripped = item.strip()
        key = stripped.casefold()
        if stripped and key not in seen:
            values.append(stripped)
            seen.add(key)
    return tuple(values)


def parse_filename(document_reference: str) -> PhotoMetadata:
    file_name = _basename(document_reference)
    extension = _extension(file_name)
    match = FILENAME_PATTERN.fullmatch(file_name)
    if not match:
        return PhotoMetadata(
            document_id=document_reference,
            file_name=file_name,
            extension=extension,
            is_standard_compliant=False,
        )

    date_token = match.group("data").upper()
    sequential_raw = match.group("seq") or ""
    sequential = sequential_raw if _is_ascii_digits(sequential_raw) else ""
    identified_by = match.group("identified_by") or ""
    identification_token = match.group("identification_date") or ""
    has_identification = bool(match.group("identified_by") or match.group("identification_date"))
    identification_date = _parse_complete_date(identification_token)
    location = match.group("local")
    if location.casefold() == EMPTY_LOCATION_TOKEN.casefold():
        location = ""

    return PhotoMetadata(
        document_id=document_reference,
        file_name=file_name,
        extension=match.group("ext"),
        date_token=date_token,
        photo_date=_parse_complete_date(date_token),
        location=location,
        people=_split_tags(match.group("pessoas"), EMPTY_PEOPLE_TOKEN),
        keywords=_split_tags(match.group("keywords"), EMPTY_KEYWORDS_TOKEN),
        sequential=sequential,
        identified_by=identified_by,
        identification_date=identification_date,
        is_standard_compliant=(
            is_valid_date_token(date_token)
            and bool(sequential)
            and (
                not has_identification
                or (bool(identified_by) and identification_date is not None)
            )
        ),
    )


def build_filename(metadata: PhotoMetadata) -> str:
    if not metadata.sequential:
        raise ValidationError("O sequencial é obrigatório para montar o nome padrão.")

    date_part = metadata.date_token.strip().upper() if metadata.date_token.strip() else (
        metadata.photo_date.strftime("%Y%m%d") if metadata.photo_date else ""
    )
    if not date_part or not is_valid_date_token(date_part):
        raise ValidationError(
            "A data deve seguir o formato AAAAMMDD, podendo usar AAAA, MM ou DD "
            "quando desconhecida."
        )

    location = sanitize_segment(metadata.location, EMPTY_LOCATION_TOKEN)
    people = sanitize_tag_list(metadata.people, EMPTY_PEOPLE_TOKEN)
    keywords = sanitize_tag_list(metadata.keywords, EMPTY_KEYWORDS_TOKEN)
    extension = metadata.extension.lstrip(".")
    if f".{extension.casefold()}" not in SUPPORTED_EXTENSIONS:
        raise ValidationError("Extensão de arquivo não suportada.")

    identification = ""
    if metadata.identified_by or metadata.identification_date:
        if not metadata.identified_by.strip() or metadata.identification_date is None:
            raise ValidationError(
                "O usuário e a data de identificação são obrigatórios para montar o nome."
            )
        identified_by = sanitize_segment(metadata.identified_by, "")
        if not identified_by:
            raise ValidationError("O usuário de identificação é inválido.")
        identification = (
            f"_{identified_by}_{metadata.identification_date.strftime('%Y%m%d')}"
        )

    return (
        f"{date_part}_{location}_{people}_{keywords}_{metadata.sequential}"
        f"{identification}.{extension}"
    )
