from uuid import uuid4

import pytest
from pydantic import ValidationError

from lectoria.domain.schemas import (
    AssessmentCreate,
    EvidenceCreate,
    Finding,
    StudentCreate,
)
from lectoria.infrastructure import models  # noqa: F401 - registers the ORM tables
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.database import Base


def test_student_rejects_empty_name() -> None:
    with pytest.raises(ValidationError):
        StudentCreate(display_name="", grade_level="2.º primaria")


def test_evidence_requires_content_reference() -> None:
    with pytest.raises(ValidationError):
        EvidenceCreate(kind="text")
    with pytest.raises(ValidationError):
        EvidenceCreate(kind="audio", file_name=None)
    evidence = EvidenceCreate(kind="text", text="Ejemplo ficticio de lectura")
    assessment = AssessmentCreate(student_id=uuid4(), evidence=[evidence])
    assert assessment.evidence[0].kind == "text"


def test_finding_requires_evidence() -> None:
    with pytest.raises(ValidationError):
        Finding(category="lectura", observation="Omite sílabas", evidence_ids=[])


def test_settings_need_no_secrets_or_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    settings = Settings(
        _env_file=None,
        env="test",
        cors_origins="http://localhost:3000, http://127.0.0.1:3000",
    )
    assert settings.allowed_origins == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    assert settings.langsmith_tracing is False
    assert settings.max_evidence_bytes > 0


def test_minimal_persistence_tables_are_registered() -> None:
    assert set(Base.metadata.tables) == {
        "students",
        "assessments",
        "evidence",
        "findings",
        "worksheets",
    }

