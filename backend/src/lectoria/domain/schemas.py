from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HealthResponse(ContractModel):
    status: str


class EvidenceKind(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    WORKSHEET = "worksheet"


class AssessmentStatus(StrEnum):
    DRAFT = "draft"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    CONFIRMED = "confirmed"


class WorksheetStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class StudentCreate(ContractModel):
    display_name: str = Field(min_length=1, max_length=120)
    grade_level: str = Field(min_length=1, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)


class StudentRead(StudentCreate):
    id: UUID
    created_at: datetime


class EvidenceCreate(ContractModel):
    kind: EvidenceKind
    text: str | None = Field(default=None, min_length=1, max_length=20000)
    file_name: str | None = Field(default=None, max_length=255)
    media_type: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def require_content_reference(self) -> "EvidenceCreate":
        if self.kind == EvidenceKind.TEXT and self.text is None:
            raise ValueError("text evidence requires text")
        if self.kind != EvidenceKind.TEXT and self.file_name is None:
            raise ValueError("file evidence requires file_name")
        return self


class EvidenceRead(EvidenceCreate):
    id: UUID
    created_at: datetime


class Finding(ContractModel):
    category: str = Field(min_length=1, max_length=80)
    observation: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[UUID] = Field(min_length=1)
    supporting_excerpt: str | None = Field(default=None, max_length=500)
    comparison_to_reference: bool = False
    reference_excerpt: str | None = Field(default=None, max_length=500)
    source_refs: list[str] = Field(default_factory=list)


class ObservationDraft(ContractModel):
    category: str = Field(min_length=1, max_length=80)
    observation: str = Field(min_length=1, max_length=2000)
    supporting_excerpt: str | None = Field(default=None, max_length=500)
    comparison_to_reference: bool = False
    reference_excerpt: str | None = Field(default=None, max_length=500)


class ExtractedContent(ContractModel):
    instructions_text: str | None = None
    response_text: str | None = None
    unclassified_content: str | None = None
    extraction_confidence: str = Field(pattern="^(clear|partial|uncertain)$")
    observations: list[ObservationDraft] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    requires_teacher_review: bool = True


class ProcessedEvidence(ContractModel):
    id: UUID
    kind: EvidenceKind
    media_type: str
    extracted_content: ExtractedContent


class AssessmentCreate(ContractModel):
    student_id: UUID
    evidence: list[EvidenceCreate] = Field(min_length=1)
    teacher_context: str | None = Field(default=None, max_length=2000)


class AssessmentRead(ContractModel):
    id: UUID
    student_id: UUID
    parent_assessment_id: UUID | None = None
    status: AssessmentStatus
    findings: list[Finding]
    evidence: list[ProcessedEvidence] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    task_instructions: str | None = None
    requires_teacher_review: bool = True
    created_at: datetime


class AssessmentConfirm(ContractModel):
    decisions: list["FindingDecision"]
    teacher_notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def unique_decisions(self) -> "AssessmentConfirm":
        indexes = [decision.index for decision in self.decisions]
        if len(indexes) != len(set(indexes)):
            raise ValueError("Each finding may have only one decision")
        return self


class FindingDecision(ContractModel):
    index: int = Field(ge=0)
    action: Literal["approve", "correct", "discard"]
    corrected_observation: str | None = Field(
        default=None, min_length=1, max_length=2000
    )
    corrected_category: str | None = Field(default=None, min_length=1, max_length=80)

    @model_validator(mode="after")
    def check_correction(self) -> "FindingDecision":
        if self.action == "correct" and not self.corrected_observation:
            raise ValueError("corrected_observation is required for corrections")
        if self.action != "correct" and (
            self.corrected_observation or self.corrected_category
        ):
            raise ValueError("corrections are only allowed with action=correct")
        return self


ReferenceId = Annotated[
    str,
    StringConstraints(
        min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
    ),
]


class WorksheetExercise(ContractModel):
    prompt: str = Field(min_length=1, max_length=1000)
    response_lines: int = Field(default=5, ge=3, le=12)
    expected_answer: str | None = Field(default=None, max_length=500)
    source_ids: list[ReferenceId] = Field(min_length=1, max_length=8)


class WorksheetPlan(ContractModel):
    objective: str = Field(min_length=1, max_length=500)
    instructions: str = Field(min_length=1, max_length=1000)
    exercises: list[WorksheetExercise] = Field(min_length=1, max_length=6)
    source_ids: list[ReferenceId] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def bounded_pdf_content(self) -> "WorksheetPlan":
        if len(self.model_dump_json().encode("utf-8")) > 16_384:
            raise ValueError("Worksheet plan exceeds the PDF content limit")
        return self


class WorksheetCreate(ContractModel):
    instructions: str | None = Field(default=None, max_length=2000)


class WorksheetRead(ContractModel):
    id: UUID
    assessment_id: UUID
    status: WorksheetStatus
    created_at: datetime
    plan: WorksheetPlan | None = None


class WorksheetSubmission(ContractModel):
    teacher_observations: str | None = Field(default=None, max_length=2000)


class StudentHistory(ContractModel):
    student_id: UUID
    assessments: list[AssessmentRead]
    worksheets: list[WorksheetRead]
