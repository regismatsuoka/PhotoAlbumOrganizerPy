from datetime import date

import pytest

from photo_album_organizer.domain.errors import ValidationError
from photo_album_organizer.domain.filename_codec import (
    build_filename,
    is_valid_date_token,
    parse_filename,
)
from photo_album_organizer.domain.metadata import PhotoMetadata


@pytest.mark.parametrize("extension", [".jpg", ".JPEG", ".PNG", ".Jpg", ".pNg"])
def test_parse_is_case_insensitive(extension):
    parsed = parse_filename(r"C:\Album\20240101_LOCAL_PESSOA_TAG_000001" + extension)
    assert parsed.is_standard_compliant


def test_parse_characterization_case():
    parsed = parse_filename(
        r"C:\Drive\Album\20220210_BARUERI-SP_REGIS-KALEO-PEDRO_"
        r"PARQUE-AQUATICO-FORMATURA_063922.jpg"
    )
    assert parsed.photo_date == date(2022, 2, 10)
    assert parsed.people == ("REGIS", "KALEO", "PEDRO")
    assert parsed.keywords == ("PARQUE", "AQUATICO", "FORMATURA")
    assert parsed.sequential == "063922"


def test_parse_partial_date_preserves_token_and_sequential():
    parsed = parse_filename("2010MMDD_LOCAL_PERSON_TAG_000123.jpg")
    assert parsed.is_standard_compliant
    assert parsed.photo_date is None
    assert parsed.date_token == "2010MMDD"
    assert parsed.sequential == "000123"


def test_parse_day_zero_is_valid_but_has_no_real_date():
    parsed = parse_filename("20240100_LOCAL_PERSON_TAG_000123.jpg")
    assert parsed.is_standard_compliant
    assert parsed.photo_date is None


@pytest.mark.parametrize(
    "token",
    ["20241301", "20240132", "20230229", "AAAA00DD", "0000MMDD", "ABC"],
)
def test_invalid_date_tokens(token):
    assert not is_valid_date_token(token)


def test_build_sanitizes_fields_and_appends_identification():
    metadata = PhotoMetadata(
        photo_date=date(2026, 11, 24),
        location="São Paulo - SP",
        people=("Régis", "João Pedro"),
        keywords=("Café da Manhã", "Férias"),
        sequential="063922",
        identified_by="Régis",
        identification_date=date(2026, 11, 24),
        extension="jpg",
    )
    assert build_filename(metadata) == (
        "20261124_SAO-PAULO-SP_REGIS-JOAO-PEDRO_CAFE-DA-MANHA-FERIAS_063922_"
        "REGIS_20261124.jpg"
    )


def test_parse_maps_empty_placeholders_to_empty_values():
    parsed = parse_filename(
        "20240101_SEM-LOCAL_SEM-PESSOAS_SEM-TAGS_000001.png"
    )
    assert parsed.location == ""
    assert parsed.people == ()
    assert parsed.keywords == ()


def test_build_requires_sequential():
    with pytest.raises(ValidationError):
        build_filename(PhotoMetadata(date_token="20240101", extension="jpg"))
