"""Worksheet reservation prevents duplicate generation across requests."""

import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lectoria.domain.schemas import WorksheetPlan, WorksheetRead
from lectoria.infrastructure.models import (
    AssessmentRecord,
    StudentRecord,
    WorksheetRecord,
)
from lectoria.infrastructure.worksheet_pdf import validate_worksheet_pdf


class ReservationLostError(Exception):
    """The reservation expired, was replaced, or was already completed."""


def worksheet_id_for(assessment_id: UUID) -> UUID:
    return uuid5(NAMESPACE_URL, f"lectoria:worksheet:{assessment_id}")


class WorksheetRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def reserve(
        self, assessment_id: UUID
    ) -> tuple[str, WorksheetRead | None, str, str, UUID | None]:
        try:
            with Session(self.engine) as session, session.begin():
                assessment = session.get(AssessmentRecord, assessment_id)
                if assessment is None:
                    raise LookupError("Assessment not found")
                if assessment.status != "confirmed":
                    raise ValueError("Assessment is not confirmed")
                student = session.get(StudentRecord, assessment.student_id)
                assert student is not None
                row = session.scalars(
                    select(WorksheetRecord)
                    .where(WorksheetRecord.assessment_id == assessment_id)
                    .with_for_update()
                ).one_or_none()
                now = datetime.now(UTC)
                if row is None:
                    token = uuid4()
                    row = WorksheetRecord(
                        id=worksheet_id_for(assessment_id),
                        assessment_id=assessment_id,
                        status="pending",
                        lease_expires_at=now + timedelta(minutes=3),
                        generation_token=token,
                        created_at=now,
                    )
                    session.add(row)
                    result = "reserved"
                elif row.status == "ready":
                    result = "ready"
                    token = None
                elif (
                    row.status == "pending"
                    and row.lease_expires_at
                    and row.lease_expires_at > now
                ):
                    result = "busy"
                    token = None
                else:
                    token = uuid4()
                    row.status = "pending"
                    row.storage_path = None
                    row.plan_payload = None
                    row.lease_expires_at = now + timedelta(minutes=3)
                    row.generation_token = token
                    result = "reserved"
                read = self._read(row) if result == "ready" else None
                return result, read, student.display_name, student.grade_level, token
        except IntegrityError:
            # Another worker won the unique assessment_id reservation.
            return "busy", None, "", "", None

    def complete(
        self,
        assessment_id: UUID,
        token: UUID,
        plan: WorksheetPlan,
        temporary: Path,
        final: Path,
        deadline: float,
    ) -> WorksheetRead:
        published = False
        try:
            with Session(self.engine) as session, session.begin():
                row = session.scalars(
                    select(WorksheetRecord)
                    .where(WorksheetRecord.assessment_id == assessment_id)
                    .with_for_update()
                ).one_or_none()
                self._require_owner(row, token)
                if (
                    final.name != f"{row.id}.{token}.pdf"
                    or final.parent.resolve() != temporary.parent.resolve()
                ):
                    raise ValueError("Invalid worksheet publication path")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Worksheet deadline exceeded")
                validate_worksheet_pdf(temporary, str(row.id))
                self._require_owner(row, token)
                if time.monotonic() >= deadline:
                    raise TimeoutError("Worksheet deadline exceeded")
                # Each attempt has a unique final path. A stale attempt cannot
                # overwrite a later attempt's PDF, even after a commit failure.
                os.replace(temporary, final)
                published = True
                row.status = "ready"
                row.plan_payload = plan.model_dump(mode="json")
                row.storage_path = str(final)
                row.lease_expires_at = None
                session.flush()
                result = self._read(row)
            return result
        except Exception:
            if published:
                final.unlink(missing_ok=True)
            raise

    def fail(self, assessment_id: UUID, token: UUID) -> None:
        with Session(self.engine) as session, session.begin():
            row = session.scalars(
                select(WorksheetRecord)
                .where(WorksheetRecord.assessment_id == assessment_id)
                .with_for_update()
            ).one_or_none()
            self._require_owner(row, token)
            row.status = "failed"
            row.storage_path = None
            row.plan_payload = None
            row.lease_expires_at = None

    @staticmethod
    def _require_owner(row: WorksheetRecord | None, token: UUID) -> None:
        if (
            row is None
            or row.status != "pending"
            or row.generation_token != token
            or row.lease_expires_at is None
            or row.lease_expires_at <= datetime.now(UTC)
        ):
            raise ReservationLostError("Worksheet reservation is no longer owned")

    def get_ready(self, worksheet_id: UUID) -> tuple[WorksheetRead, Path] | None:
        with Session(self.engine) as session:
            row = session.get(WorksheetRecord, worksheet_id)
            if row is None or row.status != "ready" or not row.storage_path:
                return None
            return self._read(row), Path(row.storage_path)

    @staticmethod
    def _read(row: WorksheetRecord) -> WorksheetRead:
        return WorksheetRead(
            id=row.id,
            assessment_id=row.assessment_id,
            status=row.status,
            created_at=row.created_at,
            plan=WorksheetPlan.model_validate(row.plan_payload)
            if row.plan_payload
            else None,
        )
