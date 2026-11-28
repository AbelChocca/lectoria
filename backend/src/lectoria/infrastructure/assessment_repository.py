"""Transactional persistence for processed assessments."""

from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, selectinload

from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import (
    AssessmentConfirm,
    AssessmentRead,
    Finding,
    ProcessedEvidence,
)
from lectoria.infrastructure.models import (
    AssessmentRecord,
    EvidenceRecord,
    FindingRecord,
    StudentRecord,
)


class AssessmentRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def student_exists(self, student_id: UUID) -> bool:
        with Session(self.engine) as session:
            return session.get(StudentRecord, student_id) is not None

    def save(
        self,
        assessment: AssessmentRead,
        inputs: list[EvidenceInput],
        storage_paths: dict[UUID, Path],
        teacher_context: str | None,
    ) -> None:
        payload = {
            "evidence": [item.model_dump(mode="json") for item in assessment.evidence],
            "warnings": assessment.warnings,
            "task_instructions": assessment.task_instructions,
        }
        with Session(self.engine) as session, session.begin():
            session.add(
                AssessmentRecord(
                    id=assessment.id,
                    student_id=assessment.student_id,
                    parent_assessment_id=assessment.parent_assessment_id,
                    status=assessment.status.value,
                    teacher_context=teacher_context,
                    analysis_payload=payload,
                    requires_teacher_review=assessment.requires_teacher_review,
                    created_at=assessment.created_at,
                )
            )
            for item in inputs:
                session.add(
                    EvidenceRecord(
                        id=item.id,
                        assessment_id=assessment.id,
                        kind=item.kind.value,
                        text=item.text,
                        storage_path=(
                            str(storage_paths[item.id])
                            if item.id in storage_paths
                            else None
                        ),
                        media_type=item.media_type,
                    )
                )
            for finding in assessment.findings:
                session.add(
                    FindingRecord(
                        assessment_id=assessment.id,
                        category=finding.category,
                        observation=finding.observation,
                        supporting_excerpt=finding.supporting_excerpt,
                        comparison_to_reference=finding.comparison_to_reference,
                        reference_excerpt=finding.reference_excerpt,
                        evidence_ids=[str(value) for value in finding.evidence_ids],
                        source_refs=[],
                    )
                )

    def get(self, assessment_id: UUID) -> AssessmentRead | None:
        statement = (
            select(AssessmentRecord)
            .where(AssessmentRecord.id == assessment_id)
            .options(selectinload(AssessmentRecord.findings))
        )
        with Session(self.engine) as session:
            record = session.scalars(statement).one_or_none()
            if record is None:
                return None
            payload = record.analysis_payload or {}
            findings = [
                Finding(
                    category=row.category,
                    observation=row.observation,
                    evidence_ids=[UUID(value) for value in row.evidence_ids],
                    supporting_excerpt=row.supporting_excerpt,
                    comparison_to_reference=row.comparison_to_reference,
                    reference_excerpt=row.reference_excerpt,
                    source_refs=row.source_refs or [],
                )
                for row in record.findings
            ]
            return AssessmentRead(
                id=record.id,
                student_id=record.student_id,
                parent_assessment_id=record.parent_assessment_id,
                status=record.status,
                findings=effective_findings(findings, record.confirmation_payload),
                evidence=[
                    ProcessedEvidence.model_validate(value)
                    for value in payload.get("evidence", [])
                ],
                warnings=payload.get("warnings", []),
                task_instructions=payload.get("task_instructions"),
                requires_teacher_review=record.requires_teacher_review,
                created_at=record.created_at,
            )

    def confirm(self, assessment_id: UUID, review: AssessmentConfirm) -> AssessmentRead:
        with Session(self.engine) as session, session.begin():
            record = session.scalars(
                select(AssessmentRecord)
                .where(AssessmentRecord.id == assessment_id)
                .options(selectinload(AssessmentRecord.findings))
                .with_for_update(of=AssessmentRecord)
            ).one_or_none()
            if record is None:
                raise LookupError("Assessment not found")
            if record.status != "awaiting_confirmation":
                if (
                    record.status == "confirmed"
                    and record.confirmation_payload == review.model_dump(mode="json")
                ):
                    return self.get(assessment_id)  # type: ignore[return-value]
                raise ValueError("Assessment cannot be confirmed in its current state")
            indexes = [item.index for item in review.decisions]
            if len(indexes) != len(record.findings) or set(indexes) != set(
                range(len(record.findings))
            ):
                raise ValueError("Every finding must have exactly one decision")
            record.confirmation_payload = review.model_dump(mode="json")
            record.status = "confirmed"
            record.requires_teacher_review = False
        result = self.get(assessment_id)
        assert result is not None
        return result


def effective_findings(
    findings: list[Finding], confirmation: dict | None
) -> list[Finding]:
    if confirmation is None:
        return findings
    decisions = {
        item.index: item
        for item in AssessmentConfirm.model_validate(confirmation).decisions
    }
    selected = []
    for index, finding in enumerate(findings):
        decision = decisions[index]
        if decision.action == "discard":
            continue
        if decision.action == "correct":
            finding = finding.model_copy(
                update={
                    "observation": decision.corrected_observation,
                    "category": decision.corrected_category or finding.category,
                }
            )
        selected.append(finding)
    return selected
