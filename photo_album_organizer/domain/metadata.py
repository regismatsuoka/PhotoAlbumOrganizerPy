from dataclasses import dataclass, replace
from datetime import date

PLACEHOLDER_DATE = "AAAAMMDD"
PLACEHOLDER_LOCATION = "SEM-LOCAL"
PLACEHOLDER_PEOPLE = "SEM-PESSOAS"
PLACEHOLDER_KEYWORDS = "SEM-TAGS"


def _has_empty_or_placeholder(
    values: tuple[str, ...],
    placeholder: str,
    fallback: str,
) -> bool:
    return not values or (
        len(values) == 1 and values[0].casefold() in {placeholder.casefold(), fallback.casefold()}
    )


@dataclass(frozen=True, slots=True)
class PhotoMetadata:
    document_id: str = ""
    file_name: str = ""
    extension: str = ""
    is_standard_compliant: bool = False
    date_token: str = ""
    photo_date: date | None = None
    location: str = ""
    people: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    sequential: str = ""
    identified_by: str = ""
    identification_date: date | None = None

    @property
    def has_no_additional_information(self) -> bool:
        return (
            self.date_token.casefold() == PLACEHOLDER_DATE.casefold()
            and self._location_is_empty("LLL", PLACEHOLDER_LOCATION)
            and _has_empty_or_placeholder(self.people, "PPP", PLACEHOLDER_PEOPLE)
            and _has_empty_or_placeholder(self.keywords, "XXX", PLACEHOLDER_KEYWORDS)
        )

    @property
    def has_incomplete_information(self) -> bool:
        token = self.date_token.upper()
        return (
            "AAAA" in token
            or "MM" in token
            or "DD" in token
            or self.location.casefold() == "lll"
            or any(person.casefold() == "ppp" for person in self.people)
            or any(keyword.casefold() == "xxx" for keyword in self.keywords)
        )

    @property
    def has_complete_information(self) -> bool:
        return (
            self.is_standard_compliant
            and not self.has_incomplete_information
            and bool(self.location.strip())
            and self.location.casefold() != PLACEHOLDER_LOCATION.casefold()
            and bool(self.people)
            and all(
                value.strip() and value.casefold() != PLACEHOLDER_PEOPLE.casefold()
                for value in self.people
            )
            and bool(self.keywords)
            and all(
                value.strip() and value.casefold() != PLACEHOLDER_KEYWORDS.casefold()
                for value in self.keywords
            )
        )

    def _location_is_empty(self, placeholder: str, fallback: str) -> bool:
        return (
            not self.location.strip()
            or self.location.casefold() in {placeholder.casefold(), fallback.casefold()}
        )

    def with_document(self, document_id: str, file_name: str) -> "PhotoMetadata":
        return replace(self, document_id=document_id, file_name=file_name)
