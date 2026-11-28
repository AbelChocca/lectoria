from pathlib import Path
from uuid import uuid4

import pytest

from lectoria.application.analyze_evidence import AnalyzeEvidence, StudentNotFoundError
from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import EvidenceKind, ExtractedContent, ObservationDraft
from lectoria.infrastructure.evidence_storage import LocalEvidenceStorage


class FakeRepository:
    def __init__(self, *, student_exists: bool = True, fail_save: bool = False) -> None:
        self.has_student = student_exists
        self.fail_save = fail_save
        self.saved = None
        self.paths = None

    def student_exists(self, student_id):
        return self.has_student

    def save(self, assessment, inputs, storage_paths, teacher_context):
        if self.fail_save:
            raise RuntimeError("database unavailable")
        self.saved = assessment
        self.paths = storage_paths


class FakeAnalyzer:
    def __init__(self, extraction: ExtractedContent) -> None:
        self.extraction = extraction
        self.calls = 0

    def analyze(self, evidence, *, teacher_context, task_instructions):
        self.calls += 1
        return self.extraction


def test_text_analysis_preserves_response_and_evidence_reference(
    tmp_path: Path,
) -> None:
    student_id = uuid4()
    item = EvidenceInput(
        id=uuid4(), kind=EvidenceKind.TEXT, media_type="text/plain", text="Leo sol"
    )
    analyzer = FakeAnalyzer(
        ExtractedContent(
            response_text="invented rewrite",
            extraction_confidence="partial",
            observations=[
                ObservationDraft(
                    category="lectura", observation="Lee sol", supporting_excerpt="sol"
                )
            ],
            warnings=["Revisar contexto"],
        )
    )
    repository = FakeRepository()
    result = AnalyzeEvidence(
        analyzer, repository, LocalEvidenceStorage(tmp_path)
    ).execute(
        student_id=student_id,
        evidence=[item],
        teacher_context="Clase ficticia",
        task_instructions="Leer palabras",
    )
    assert result.status == "awaiting_confirmation"
    assert result.requires_teacher_review is True
    assert result.evidence[0].extracted_content.response_text == "Leo sol"
    assert result.evidence[0].extracted_content.instructions_text is None
    assert result.task_instructions == "Leer palabras"
    assert result.findings[0].evidence_ids == [item.id]
    assert result.findings[0].supporting_excerpt == "sol"
    assert repository.saved == result
    assert analyzer.calls == 1


def test_insufficient_file_evidence_can_have_zero_findings(tmp_path: Path) -> None:
    item = EvidenceInput(
        id=uuid4(),
        kind=EvidenceKind.IMAGE,
        media_type="image/png",
        data=b"synthetic",
        extension=".png",
    )
    analyzer = FakeAnalyzer(
        ExtractedContent(
            response_text=None,
            unclassified_content="Un dibujo sin texto legible",
            extraction_confidence="uncertain",
            observations=[],
            warnings=["No hay respuesta lingüística identificable"],
        )
    )
    repository = FakeRepository()
    result = AnalyzeEvidence(
        analyzer, repository, LocalEvidenceStorage(tmp_path)
    ).execute(student_id=uuid4(), evidence=[item])
    assert result.findings == []
    assert result.requires_teacher_review is True
    assert result.warnings
    assert repository.paths[item.id].read_bytes() == b"synthetic"
    assert repository.paths[item.id].stat().st_mode & 0o777 == 0o600


def test_visible_instruction_is_not_treated_as_student_response(tmp_path: Path) -> None:
    item = EvidenceInput(
        id=uuid4(),
        kind=EvidenceKind.IMAGE,
        media_type="image/png",
        data=b"synthetic",
        extension=".png",
    )
    analyzer = FakeAnalyzer(
        ExtractedContent(
            instructions_text="Lee sol",
            response_text=None,
            extraction_confidence="uncertain",
            observations=[
                ObservationDraft(
                    category="lectura",
                    observation="Palabra sol",
                    supporting_excerpt="sol",
                )
            ],
        )
    )
    result = AnalyzeEvidence(
        analyzer, FakeRepository(), LocalEvidenceStorage(tmp_path)
    ).execute(student_id=uuid4(), evidence=[item])
    extracted = result.evidence[0].extracted_content
    assert extracted.instructions_text == "Lee sol"
    assert extracted.response_text is None
    assert extracted.observations == []
    assert result.findings == []


def test_ungrounded_observation_is_removed(tmp_path: Path) -> None:
    item = EvidenceInput(
        id=uuid4(), kind=EvidenceKind.TEXT, media_type="text/plain", text="Leo sol"
    )
    analyzer = FakeAnalyzer(
        ExtractedContent(
            response_text="Leo sol",
            extraction_confidence="clear",
            observations=[
                ObservationDraft(
                    category="lectura",
                    observation="Palabra no observada",
                    supporting_excerpt="luna",
                )
            ],
        )
    )
    result = AnalyzeEvidence(
        analyzer, FakeRepository(), LocalEvidenceStorage(tmp_path)
    ).execute(student_id=uuid4(), evidence=[item])
    assert result.findings == []
    assert result.evidence[0].extracted_content.observations == []
    assert "omitted" in result.warnings[0]


def test_comparison_requires_literal_teacher_reference(tmp_path: Path) -> None:
    item = EvidenceInput(
        id=uuid4(), kind=EvidenceKind.TEXT, media_type="text/plain", text="Leo sol"
    )
    comparison = ObservationDraft(
        category="lectura",
        observation="Compara con sol",
        supporting_excerpt="sol",
        comparison_to_reference=True,
        reference_excerpt="sol",
    )
    analyzer = FakeAnalyzer(
        ExtractedContent(
            response_text="Leo sol",
            extraction_confidence="clear",
            observations=[comparison],
        )
    )
    use_case = AnalyzeEvidence(
        analyzer, FakeRepository(), LocalEvidenceStorage(tmp_path)
    )
    without_reference = use_case.execute(student_id=uuid4(), evidence=[item])
    assert without_reference.findings == []
    assert "reference" in without_reference.warnings[0]
    with_reference = use_case.execute(
        student_id=uuid4(), evidence=[item], task_instructions="Leer sol"
    )
    assert with_reference.findings[0].comparison_to_reference is True
    assert with_reference.findings[0].reference_excerpt == "sol"


def test_missing_student_skips_gemini(tmp_path: Path) -> None:
    analyzer = FakeAnalyzer(ExtractedContent(extraction_confidence="uncertain"))
    item = EvidenceInput(
        id=uuid4(), kind=EvidenceKind.TEXT, media_type="text/plain", text="x"
    )
    with pytest.raises(StudentNotFoundError):
        AnalyzeEvidence(
            analyzer,
            FakeRepository(student_exists=False),
            LocalEvidenceStorage(tmp_path),
        ).execute(student_id=uuid4(), evidence=[item])
    assert analyzer.calls == 0


def test_failed_transaction_removes_saved_file(tmp_path: Path) -> None:
    item = EvidenceInput(
        id=uuid4(),
        kind=EvidenceKind.AUDIO,
        media_type="audio/mpeg",
        data=b"synthetic",
        extension=".mp3",
    )
    analyzer = FakeAnalyzer(ExtractedContent(extraction_confidence="uncertain"))
    with pytest.raises(RuntimeError, match="database unavailable"):
        AnalyzeEvidence(
            analyzer,
            FakeRepository(fail_save=True),
            LocalEvidenceStorage(tmp_path),
        ).execute(student_id=uuid4(), evidence=[item])
    assert list(tmp_path.rglob("*.mp3")) == []
