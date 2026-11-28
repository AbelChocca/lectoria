from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import (
    AssessmentConfirm,
    AssessmentRead,
    EvidenceKind,
    ExtractedContent,
    Finding,
    ProcessedEvidence,
)
from lectoria.infrastructure import assessment_repository as repository_module
from lectoria.infrastructure.assessment_repository import AssessmentRepository
from lectoria.infrastructure.models import (
    AssessmentRecord,
    EvidenceRecord,
    FindingRecord,
)


class FakeScalars:
    def __init__(self, record):
        self.record = record

    def one_or_none(self):
        return self.record


class FakeSession:
    def __init__(self) -> None:
        self.added = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def begin(self):
        return self

    def add(self, record):
        self.added.append(record)

    def scalars(self, statement):
        assessment = next(
            record for record in self.added if isinstance(record, AssessmentRecord)
        )
        assessment.findings = [
            record for record in self.added if isinstance(record, FindingRecord)
        ]
        return FakeScalars(assessment)


def test_repository_persists_and_rehydrates_common_contract(
    monkeypatch, tmp_path: Path
):
    session = FakeSession()
    monkeypatch.setattr(repository_module, "Session", lambda _engine: session)
    student_id, assessment_id, evidence_id, parent_id = (
        uuid4(), uuid4(), uuid4(), uuid4()
    )
    finding = Finding(
        category="lectura",
        observation="Lee sol",
        evidence_ids=[evidence_id],
        supporting_excerpt="sol",
    )
    assessment = AssessmentRead(
        id=assessment_id,
        student_id=student_id,
        parent_assessment_id=parent_id,
        status="awaiting_confirmation",
        findings=[finding],
        evidence=[
            ProcessedEvidence(
                id=evidence_id,
                kind=EvidenceKind.TEXT,
                media_type="text/plain",
                extracted_content=ExtractedContent(
                    response_text="sol", extraction_confidence="clear"
                ),
            )
        ],
        warnings=["Revisar lectura"],
        task_instructions="Leer sol",
        requires_teacher_review=True,
        created_at=datetime.now(UTC),
    )
    evidence = EvidenceInput(
        id=evidence_id, kind=EvidenceKind.TEXT, media_type="text/plain", text="sol"
    )
    repository = AssessmentRepository(engine=object())
    repository.save(assessment, [evidence], {}, "Clase ficticia")
    rows = {type(record): record for record in session.added}
    assert rows[AssessmentRecord].analysis_payload["warnings"] == ["Revisar lectura"]
    assert rows[AssessmentRecord].teacher_context == "Clase ficticia"
    assert rows[AssessmentRecord].parent_assessment_id == parent_id
    assert rows[EvidenceRecord].text == "sol"
    assert rows[EvidenceRecord].storage_path is None
    assert rows[FindingRecord].evidence_ids == [str(evidence_id)]
    assert rows[FindingRecord].supporting_excerpt == "sol"
    assert rows[FindingRecord].comparison_to_reference is False
    assert repository.get(assessment_id) == assessment


def test_confirmation_keeps_original_findings_and_applies_teacher_review(monkeypatch):
    session = FakeSession()
    monkeypatch.setattr(repository_module, "Session", lambda _engine: session)
    assessment_id, student_id, evidence_id = uuid4(), uuid4(), uuid4()
    record = AssessmentRecord(
        id=assessment_id,
        student_id=student_id,
        status="awaiting_confirmation",
        analysis_payload={},
        requires_teacher_review=True,
        created_at=datetime.now(UTC),
    )
    original = FindingRecord(
        assessment_id=assessment_id,
        category="lectura",
        observation="Lectura rápida",
        supporting_excerpt="sol",
        comparison_to_reference=False,
        reference_excerpt=None,
        evidence_ids=[str(evidence_id)],
        source_refs=[],
    )
    session.add(record)
    session.add(original)
    review = AssessmentConfirm.model_validate({
        "decisions": [{
            "index": 0, "action": "correct",
            "corrected_observation": "Lectura oral con pausas",
        }],
        "teacher_notes": "Observación ficticia",
    })
    repository = AssessmentRepository(object())
    result = repository.confirm(assessment_id, review)
    assert result.status == "confirmed"
    assert result.requires_teacher_review is False
    assert result.findings[0].observation == "Lectura oral con pausas"
    assert result.findings[0].evidence_ids == [evidence_id]
    assert original.observation == "Lectura rápida"
    assert record.confirmation_payload == review.model_dump(mode="json")
    assert repository.confirm(assessment_id, review) == result
