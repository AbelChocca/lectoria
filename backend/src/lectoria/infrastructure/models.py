from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lectoria.infrastructure.database import Base


class StudentRecord(Base):
    __tablename__ = "students"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    display_name: Mapped[str] = mapped_column(String(120))
    grade_level: Mapped[str] = mapped_column(String(40))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    assessments: Mapped[list["AssessmentRecord"]] = relationship(
        back_populates="student"
    )


class AssessmentRecord(Base):
    __tablename__ = "assessments"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    student_id: Mapped[UUID] = mapped_column(ForeignKey("students.id"), index=True)
    parent_assessment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("assessments.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(40), default="draft")
    teacher_context: Mapped[str | None] = mapped_column(Text)
    analysis_payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    confirmation_payload: Mapped[dict | None] = mapped_column(JSONB)
    requires_teacher_review: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    student: Mapped[StudentRecord] = relationship(back_populates="assessments")
    evidence: Mapped[list["EvidenceRecord"]] = relationship(back_populates="assessment")
    findings: Mapped[list["FindingRecord"]] = relationship(
        back_populates="assessment", order_by="FindingRecord.id"
    )
    worksheets: Mapped[list["WorksheetRecord"]] = relationship(
        back_populates="assessment"
    )


class EvidenceRecord(Base):
    __tablename__ = "evidence"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    assessment_id: Mapped[UUID] = mapped_column(
        ForeignKey("assessments.id"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str | None] = mapped_column(Text)
    storage_path: Mapped[str | None] = mapped_column(Text)
    media_type: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    assessment: Mapped[AssessmentRecord] = relationship(back_populates="evidence")


class FindingRecord(Base):
    __tablename__ = "findings"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    assessment_id: Mapped[UUID] = mapped_column(
        ForeignKey("assessments.id"), index=True
    )
    category: Mapped[str] = mapped_column(String(80))
    observation: Mapped[str] = mapped_column(Text)
    supporting_excerpt: Mapped[str | None] = mapped_column(Text)
    comparison_to_reference: Mapped[bool] = mapped_column(Boolean, default=False)
    reference_excerpt: Mapped[str | None] = mapped_column(Text)
    evidence_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)
    source_refs: Mapped[list[str]] = mapped_column(JSONB, default=list)
    assessment: Mapped[AssessmentRecord] = relationship(back_populates="findings")


class WorksheetRecord(Base):
    __tablename__ = "worksheets"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    assessment_id: Mapped[UUID] = mapped_column(
        ForeignKey("assessments.id"), index=True, unique=True
    )
    status: Mapped[str] = mapped_column(String(20), default="pending")
    storage_path: Mapped[str | None] = mapped_column(Text)
    plan_payload: Mapped[dict | None] = mapped_column(JSONB)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    generation_token: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    assessment: Mapped[AssessmentRecord] = relationship(back_populates="worksheets")
