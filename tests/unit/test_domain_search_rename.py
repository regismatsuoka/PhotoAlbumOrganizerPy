from datetime import date

import pytest

from photo_album_organizer.domain.errors import ConflictError, ValidationError
from photo_album_organizer.domain.filename_codec import parse_filename
from photo_album_organizer.domain.rename_plan import (
    MetadataDraft,
    create_rename_plan,
    next_sequential,
)
from photo_album_organizer.domain.search import PhotoSearchCriteria, search_photos


def test_search_combines_filters_with_intersection_semantics():
    photos = [
        parse_filename("20240101_SAO-PAULO_REGIS_PARQUE_000001.jpg"),
        parse_filename("20240102_SAO-PAULO_MARIA_PRAIA_000002.jpg"),
        parse_filename("20240103_RIO_REGIS_PARQUE_000003.jpg"),
    ]
    results = search_photos(
        photos, PhotoSearchCriteria(location="SAO", person="regis")
    )
    assert tuple(photo.file_name for photo in results) == (
        "20240101_SAO-PAULO_REGIS_PARQUE_000001.jpg",
    )


def test_completeness_filters_are_exact():
    without = parse_filename("AAAAMMDD_SEM-LOCAL_SEM-PESSOAS_SEM-TAGS_000001.jpg")
    incomplete = parse_filename("2010MMDD_LOCAL_PPP_XXX_000002.jpg")
    complete = parse_filename("20240101_LOCAL_PERSON_TAG_000003.jpg")
    assert search_photos(
        [without], PhotoSearchCriteria(only_without_information=True)
    )
    assert search_photos([incomplete], PhotoSearchCriteria(only_incomplete=True))
    assert search_photos([complete], PhotoSearchCriteria(only_complete=True)) == (complete,)
    assert not search_photos(
        [without], PhotoSearchCriteria(only_complete=True)
    )


def test_batch_preserves_real_people_and_keywords():
    source = parse_filename("20240101_LOCAL_REGIS-KALEO_FERIAS-PRAIA_000001.jpg")
    plan = create_rename_plan(
        [source],
        MetadataDraft("20250101", date(2025, 1, 1), "NOVO", ("MARIA",), ("TAG",)),
        [source.file_name],
        "USUARIO",
        date(2026, 11, 25),
        batch=True,
    )
    assert plan.steps[0].new_name == (
        "20250101_NOVO_REGIS-KALEO_FERIAS-PRAIA_000001_USUARIO_20261125.jpg"
    )


def test_individual_edit_allocates_next_sequential():
    assert next_sequential(
        [
            parse_filename("photo.jpg"),
            parse_filename("20240101_LOCAL_PERSON_TAG_000009.jpg"),
        ]
    ) == 10


def test_batch_rejects_source_without_sequential():
    source = parse_filename("IMG_20240101.jpg")
    with pytest.raises(ValidationError, match="não possui sequencial"):
        create_rename_plan(
            [source],
            MetadataDraft("20240101", date(2024, 1, 1)),
            [source.file_name],
            "USUARIO",
            date(2026, 11, 25),
            batch=True,
        )


def test_plan_rejects_existing_destination():
    source = parse_filename("20240101_LOCAL_PERSON_TAG_000001.jpg")
    with pytest.raises(ConflictError):
        create_rename_plan(
            [source],
            MetadataDraft("20240202", date(2024, 2, 2), "LOCAL", ("PERSON",), ("TAG",)),
            [source.file_name, "20240202_LOCAL_PERSON_TAG_000001_USUARIO_20261125.jpg"],
            "USUARIO",
            date(2026, 11, 25),
            batch=False,
        )
