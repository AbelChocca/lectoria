"""Coordinate evidence analysis and atomic assessment persistence."""

from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import (
    AssessmentRead,
    AssessmentStatus,
    EvidenceKind,
    ExtractedContent,
    Finding,
    ProcessedEvidence,
)
from lectoria.infrastructure.assessment_repository import AssessmentRepository
from lectoria.infrastructure.evidence_storage import LocalEvidenceStorage


class StudentNotFoundError(Exception):
    pass


class EvidenceAnalyzer(Protocol):
    def analyze(
        self,
        evidence: EvidenceInput,
        *,
        teacher_context: str | None,
        task_instructions: str | None,
    ) -> ExtractedContent: ...


class AnalyzeEvidence:
    def __init__(
        self,
        analyzer: EvidenceAnalyzer,
        repository: AssessmentRepository,
        storage: LocalEvidenceStorage,
    ) -> None:
        self.analyzer = analyzer
        self.repository = repository
        self.storage = storage

    def execute(
        self,
        *,
        student_id: UUID,
        evidence: list[EvidenceInput],
        teacher_context: str | None = None,
        task_instructions: str | None = None,
        parent_assessment_id: UUID | None = None,
    ) -> AssessmentRead:
        if not evidence:
            raise ValueError("At least one evidence item is required")
        if not self.repository.student_exists(student_id):
            raise StudentNotFoundError

        assessment_id = uuid4()
        processed: list[ProcessedEvidence] = []
        findings: list[Finding] = []
        warnings: list[str] = []
        for item in evidence:
            extraction: ExtractedContent = self.analyzer.analyze(
                item,
                teacher_context=teacher_context,
                task_instructions=task_instructions,
            )
            extraction = extraction.model_copy(deep=True)
            if item.kind == EvidenceKind.TEXT:
                extraction = extraction.model_copy(
                    update={"response_text": item.text, "instructions_text": None}
                )
            response = " ".join((extraction.response_text or "").casefold().split())
            grounded = []
            for observation in extraction.observations:
                excerpt = " ".join(
                    (observation.supporting_excerpt or "").casefold().split()
                )
                if excerpt and excerpt in response:
                    reference = " ".join((task_instructions or "").casefold().split())
                    reference_excerpt = " ".join(
                        (observation.reference_excerpt or "").casefold().split()
                    )
                    if observation.comparison_to_reference and (
                        not reference_excerpt or reference_excerpt not in reference
                    ):
                        extraction.warnings.append(
                            "A comparison was omitted because no matching teacher "
                            "reference was provided"
                        )
                    else:
                        grounded.append(
                            observation
                            if observation.comparison_to_reference
                            else observation.model_copy(
                                update={"reference_excerpt": None}
                            )
                        )
                else:
                    extraction.warnings.append(
                        "An observation was omitted because its supporting text "
                        "could not be verified"
                    )
            extraction = extraction.model_copy(update={"observations": grounded})
            processed.append(
                ProcessedEvidence(
                    id=item.id,
                    kind=item.kind,
                    media_type=item.media_type,
                    extracted_content=extraction,
                )
            )
            warnings.extend(extraction.warnings)
            for observation in extraction.observations:
                findings.append(
                    Finding(
                        category=observation.category,
                        observation=observation.observation,
                        supporting_excerpt=observation.supporting_excerpt,
                        comparison_to_reference=observation.comparison_to_reference,
                        reference_excerpt=observation.reference_excerpt,
                        evidence_ids=[item.id],
                    )
                )

        result = AssessmentRead(
            id=assessment_id,
            student_id=student_id,
            parent_assessment_id=parent_assessment_id,
            status=AssessmentStatus.AWAITING_CONFIRMATION,
            findings=findings,
            evidence=processed,
            warnings=warnings,
            task_instructions=task_instructions,
            requires_teacher_review=True,
            created_at=datetime.now(UTC),
        )
        paths = []
        storage_paths = {}
        try:
            for item in evidence:
                if item.data is not None and item.extension is not None:
                    path = self.storage.save(
                        assessment_id, item.id, item.extension, item.data
                    )
                    paths.append(path)
                    storage_paths[item.id] = path
            self.repository.save(result, evidence, storage_paths, teacher_context)
        except Exception:
            self.storage.remove(paths)
            raise
        return result
