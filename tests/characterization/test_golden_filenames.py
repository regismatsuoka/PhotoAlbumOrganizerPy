import json
from pathlib import Path

from photo_album_organizer.domain.filename_codec import parse_filename


def test_versioned_filename_corpus():
    path = Path(__file__).parents[1] / "golden_filenames.json"
    corpus = json.loads(path.read_text(encoding="utf-8"))
    assert corpus["contract_version"] == 1
    for case in corpus["cases"]:
        parsed = parse_filename(case["filename"])
        assert parsed.is_standard_compliant is case["compliant"], case["name"]
        if "date" in case:
            assert (
                parsed.photo_date.isoformat() if parsed.photo_date else None
            ) == case["date"], case["name"]
        if "date_token" in case:
            assert parsed.date_token == case["date_token"], case["name"]
        if "people" in case:
            assert list(parsed.people) == case["people"], case["name"]
        if "identified_by" in case:
            assert parsed.identified_by == case["identified_by"], case["name"]
