from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from test_pedagogical_tools import evidence, plan

from lectoria.infrastructure import worksheet_repository as repository_module
from lectoria.infrastructure.models import AssessmentRecord, StudentRecord
from lectoria.infrastructure.worksheet_pdf import WorksheetPdfRenderer
from lectoria.infrastructure.worksheet_repository import (
    ReservationLostError,
    WorksheetRepository,
    worksheet_id_for,
)


class FakeScalars:
    def __init__(self, store):
        self.store = store

    def one_or_none(self):
        return self.store.row


class FakeSession:
    def __init__(self, store):
        self.store = store

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def begin(self):
        return self

    def get(self, model, _id):
        if model is AssessmentRecord:
            return self.store.assessment
        if model is StudentRecord:
            return self.store.student
        return self.store.row

    def scalars(self, _statement):
        return FakeScalars(self.store)

    def add(self, row):
        self.store.row = row

    def flush(self):
        pass


class Store:
    def __init__(self):
        student_id = uuid4()
        self.assessment = AssessmentRecord(
            id=uuid4(), student_id=student_id, status="confirmed"
        )
        self.student = StudentRecord(
            id=student_id, display_name="Alias ficticio", grade_level="3.º"
        )
        self.row = None


def test_expired_reservation_cannot_complete_or_fail_new_attempt(
    monkeypatch, tmp_path: Path
):
    store = Store()
    monkeypatch.setattr(
        repository_module, "Session", lambda _engine: FakeSession(store)
    )
    repository = WorksheetRepository(object())
    assessment_id = store.assessment.id
    first = repository.reserve(assessment_id)
    old_token = first[4]
    assert first[0] == "reserved" and old_token is not None
    assert repository.reserve(assessment_id)[0] == "busy"

    store.row.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    with pytest.raises(ReservationLostError):
        repository.fail(assessment_id, old_token)
    second = repository.reserve(assessment_id)
    new_token = second[4]
    assert second[0] == "reserved" and new_token != old_token

    temporary = tmp_path / "second.tmp.pdf"
    worksheet_id = worksheet_id_for(assessment_id)
    WorksheetPdfRenderer().render(
        plan(),
        destination=temporary,
        worksheet_id=str(worksheet_id),
        student_name="Alias ficticio",
        grade_level="3.º",
        session_date=date.today(),
        sources={"IES2016-04": evidence()},
    )
    old_final = tmp_path / f"{worksheet_id}.{old_token}.pdf"
    with pytest.raises(ReservationLostError):
        repository.complete(
            assessment_id, old_token, plan(), temporary, old_final, float("inf")
        )
    assert temporary.exists() and not old_final.exists()
    with pytest.raises(ReservationLostError):
        repository.fail(assessment_id, old_token)

    new_final = tmp_path / f"{worksheet_id}.{new_token}.pdf"
    result = repository.complete(
        assessment_id, new_token, plan(), temporary, new_final, float("inf")
    )
    assert result.status == "ready"
    assert new_final.exists() and not temporary.exists()
    assert store.row.storage_path == str(new_final)
    with pytest.raises(ReservationLostError):
        repository.fail(assessment_id, old_token)
    assert new_final.exists()


def test_expired_owner_is_rejected_even_without_new_reservation(monkeypatch):
    store = Store()
    monkeypatch.setattr(
        repository_module, "Session", lambda _engine: FakeSession(store)
    )
    repository = WorksheetRepository(object())
    token = repository.reserve(store.assessment.id)[4]
    store.row.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    with pytest.raises(ReservationLostError):
        repository.fail(store.assessment.id, token)
    assert store.row.status == "pending"


def test_expiration_during_pdf_validation_prevents_publication(
    monkeypatch, tmp_path: Path
):
    store = Store()
    monkeypatch.setattr(
        repository_module, "Session", lambda _engine: FakeSession(store)
    )
    repository = WorksheetRepository(object())
    assessment_id = store.assessment.id
    token = repository.reserve(assessment_id)[4]
    temporary = tmp_path / "pending.pdf"
    temporary.write_bytes(b"synthetic")
    final = tmp_path / f"{worksheet_id_for(assessment_id)}.{token}.pdf"

    def expire_during_validation(_path, _worksheet_id):
        store.row.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)

    monkeypatch.setattr(
        repository_module, "validate_worksheet_pdf", expire_during_validation
    )
    with pytest.raises(ReservationLostError):
        repository.complete(
            assessment_id, token, plan(), temporary, final, float("inf")
        )
    assert temporary.exists()
    assert not final.exists()
