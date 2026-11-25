from dataclasses import dataclass
from datetime import date

from photo_album_organizer.domain.metadata import PhotoMetadata


@dataclass(frozen=True, slots=True)
class PhotoSearchCriteria:
    date_from: date | None = None
    date_to: date | None = None
    location: str | None = None
    person: str | None = None
    keyword: str | None = None
    free_text: str | None = None
    only_non_compliant: bool = False
    only_without_information: bool = False
    only_incomplete: bool = False
    only_complete: bool = False


def search_photos(
    photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata],
    criteria: PhotoSearchCriteria,
) -> tuple[PhotoMetadata, ...]:
    return tuple(
        photo
        for photo in photos
        if (not criteria.only_non_compliant or not photo.is_standard_compliant)
        and (
            not criteria.only_without_information
            or photo.has_no_additional_information
        )
        and (not criteria.only_incomplete or photo.has_incomplete_information)
        and (not criteria.only_complete or photo.has_complete_information)
        and (
            criteria.date_from is None
            or (photo.photo_date is not None and photo.photo_date >= criteria.date_from)
        )
        and (
            criteria.date_to is None
            or (photo.photo_date is not None and photo.photo_date <= criteria.date_to)
        )
        and (
            not criteria.location
            or criteria.location.casefold() in photo.location.casefold()
        )
        and (
            not criteria.person
            or any(criteria.person.casefold() in person.casefold() for person in photo.people)
        )
        and (
            not criteria.keyword
            or any(criteria.keyword.casefold() in keyword.casefold() for keyword in photo.keywords)
        )
        and (
            not criteria.free_text
            or criteria.free_text.casefold() in photo.file_name.casefold()
        )
    )


def distinct_locations(photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata]) -> tuple[str, ...]:
    return _distinct(photo.location for photo in photos if photo.location)


def distinct_people(photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata]) -> tuple[str, ...]:
    excluded = {"ppp", "sem-pessoas"}
    return _distinct(
        person for photo in photos for person in photo.people if person.casefold() not in excluded
    )


def distinct_keywords(photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata]) -> tuple[str, ...]:
    return _distinct(keyword for photo in photos for keyword in photo.keywords)


def _distinct(values) -> tuple[str, ...]:
    by_folded: dict[str, str] = {}
    for value in values:
        by_folded.setdefault(value.casefold(), value)
    return tuple(sorted(by_folded.values(), key=str.casefold))
