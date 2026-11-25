from dataclasses import dataclass, replace
from datetime import date

from photo_album_organizer.domain.errors import ConflictError, ValidationError
from photo_album_organizer.domain.filename_codec import build_filename
from photo_album_organizer.domain.metadata import PhotoMetadata


@dataclass(frozen=True, slots=True)
class RenameStep:
    source_id: str
    old_name: str
    new_name: str
    sequential: str


@dataclass(frozen=True, slots=True)
class RenamePlan:
    steps: tuple[RenameStep, ...]


@dataclass(frozen=True, slots=True)
class MetadataDraft:
    date_token: str
    photo_date: date | None = None
    location: str = ""
    people: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()


def _has_real_tags(values: tuple[str, ...], placeholder: str, fallback: str) -> bool:
    filtered = [value for value in values if value.strip()]
    excluded = {placeholder.casefold(), fallback.casefold()}
    return bool(filtered) and any(value.casefold() not in excluded for value in filtered)


def next_sequential(photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata]) -> int:
    values = [int(photo.sequential) for photo in photos if photo.sequential.isdigit()]
    return (max(values) if values else 0) + 1


def format_sequential(value: int) -> str:
    return f"{value:06d}"


def metadata_for_edit(
    source: PhotoMetadata,
    draft: MetadataDraft,
    identified_by: str,
    identification_date: date,
    *,
    preserve_existing_tags: bool,
) -> PhotoMetadata:
    people = (
        source.people
        if preserve_existing_tags and _has_real_tags(source.people, "PPP", "SEM-PESSOAS")
        else draft.people
    )
    keywords = (
        source.keywords
        if preserve_existing_tags and _has_real_tags(source.keywords, "XXX", "SEM-TAGS")
        else draft.keywords
    )
    return replace(
        source,
        date_token=draft.date_token,
        photo_date=draft.photo_date,
        location=draft.location,
        people=people,
        keywords=keywords,
        identified_by=identified_by,
        identification_date=identification_date,
        is_standard_compliant=True,
    )


def create_rename_plan(
    sources: tuple[PhotoMetadata, ...] | list[PhotoMetadata],
    draft: MetadataDraft,
    existing_names: set[str] | tuple[str, ...] | list[str],
    identified_by: str,
    identification_date: date,
    *,
    batch: bool,
    case_insensitive: bool = True,
    album_photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata] | None = None,
) -> RenamePlan:
    if not sources:
        raise ValidationError("Selecione pelo menos uma foto.")
    if not identified_by.strip():
        raise ValidationError("Identifique-se antes de salvar a alteração.")

    all_sources = tuple(sources)
    next_value = next_sequential(tuple(album_photos) if album_photos is not None else all_sources)
    steps: list[RenameStep] = []
    new_names: set[str] = set()

    for source in all_sources:
        edited = metadata_for_edit(
            source,
            draft,
            identified_by,
            identification_date,
            preserve_existing_tags=batch,
        )
        if not edited.sequential:
            if batch:
                raise ValidationError(
                    f"A foto '{source.file_name}' não possui sequencial e não pode ser "
                    "alterada em lote."
                )
            edited = replace(edited, sequential=format_sequential(next_value))
            next_value += 1

        new_name = build_filename(edited)
        normalized = new_name.casefold() if case_insensitive else new_name
        if normalized in new_names:
            raise ConflictError("Os nomes gerados para as fotos marcadas não são únicos.")
        new_names.add(normalized)
        steps.append(RenameStep(source.document_id, source.file_name, new_name, edited.sequential))

    existing = {
        name.casefold() if case_insensitive else name
        for name in existing_names
    }
    for step in steps:
        normalized_old = step.old_name.casefold() if case_insensitive else step.old_name
        normalized_new = step.new_name.casefold() if case_insensitive else step.new_name
        if normalized_new in existing and normalized_new != normalized_old:
            raise ConflictError("Já existe um arquivo com um dos nomes gerados.")

    return RenamePlan(tuple(steps))
