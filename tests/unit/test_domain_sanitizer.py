import pytest

from photo_album_organizer.domain.sanitizer import sanitize_segment, sanitize_tag_list


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("São Paulo", "SAO-PAULO"),
        ("José", "JOSE"),
        ("Açúcar", "ACUCAR"),
        ("Montréal", "MONTREAL"),
        ("Côte d'Ivoire", "COTE-D-IVOIRE"),
        ("hello___world", "HELLO-WORLD"),
        ("hello--world", "HELLO-WORLD"),
        ("---", "FALLBACK"),
        ("local\\path", "LOCAL-PATH"),
    ],
)
def test_sanitize_segment_characterization(source, expected):
    assert sanitize_segment(source, "FALLBACK") == expected


def test_sanitize_tags_deduplicates_case_insensitively():
    assert sanitize_tag_list(["Person", "PERSON", "person"], "FALLBACK") == "PERSON"


def test_sanitize_tags_filters_empty_values():
    assert sanitize_tag_list(["valid-tag", "@#$%", "another-tag"], "FALLBACK") == (
        "VALID-TAG-ANOTHER-TAG"
    )
