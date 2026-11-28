"""Validated input passed from the API to the analysis use case."""

from dataclasses import dataclass
from uuid import UUID

from lectoria.domain.schemas import EvidenceKind


@dataclass(frozen=True)
class EvidenceInput:
    id: UUID
    kind: EvidenceKind
    media_type: str
    text: str | None = None
    data: bytes | None = None
    extension: str | None = None
