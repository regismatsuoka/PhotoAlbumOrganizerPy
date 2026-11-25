from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from photo_album_organizer.domain.errors import AlbumError
from photo_album_organizer.domain.metadata import PhotoMetadata
from photo_album_organizer.domain.rename_plan import (
    MetadataDraft,
    RenamePlan,
    create_rename_plan,
)
from photo_album_organizer.storage.contracts import AlbumStorage


class MutationStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class MutationOutcome:
    document_id: str
    file_name: str
    status: MutationStatus
    message: str = ""
    resulting_name: str | None = None


@dataclass(frozen=True, slots=True)
class MutationResult:
    outcomes: tuple[MutationOutcome, ...]

    @property
    def succeeded(self) -> int:
        return sum(outcome.status is MutationStatus.SUCCESS for outcome in self.outcomes)

    @property
    def failed(self) -> int:
        return len(self.outcomes) - self.succeeded


class EditorService:
    def __init__(self, storage: AlbumStorage) -> None:
        self.storage = storage

    async def plan(
        self,
        photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata],
        draft: MetadataDraft,
        identified_by: str,
        identification_date: date,
        *,
        batch: bool,
    ) -> RenamePlan:
        documents = await self.storage.list_documents()
        all_names = [document.name for document in documents]
        from photo_album_organizer.domain.filename_codec import parse_filename

        all_photos = [
            parse_filename(name).with_document(document.document_id, name)
            for document in documents
            for name in [document.name]
        ]
        return create_rename_plan(
            photos,
            draft,
            all_names,
            identified_by,
            identification_date,
            batch=batch,
            case_insensitive=self.storage.capabilities.case_insensitive_names,
            album_photos=all_photos,
        )

    async def apply(self, plan: RenamePlan) -> MutationResult:
        outcomes: list[MutationOutcome] = []
        for step in plan.steps:
            try:
                updated = await self.storage.rename(step.source_id, step.new_name)
            except (AlbumError, FileNotFoundError, OSError) as error:
                outcomes.append(
                    MutationOutcome(
                        step.source_id,
                        step.old_name,
                        MutationStatus.FAILED,
                        str(error),
                    )
                )
                continue
            outcomes.append(
                MutationOutcome(
                    step.source_id,
                    step.old_name,
                    MutationStatus.SUCCESS,
                    resulting_name=updated.name,
                )
            )
        return MutationResult(tuple(outcomes))

    async def delete(
        self, photos: tuple[PhotoMetadata, ...] | list[PhotoMetadata]
    ) -> MutationResult:
        outcomes: list[MutationOutcome] = []
        for photo in photos:
            try:
                await self.storage.delete(photo.document_id)
            except (AlbumError, FileNotFoundError, OSError) as error:
                outcomes.append(
                    MutationOutcome(
                        photo.document_id,
                        photo.file_name,
                        MutationStatus.FAILED,
                        str(error),
                    )
                )
                continue
            outcomes.append(
                MutationOutcome(
                    photo.document_id,
                    photo.file_name,
                    MutationStatus.SUCCESS,
                )
            )
        return MutationResult(tuple(outcomes))
