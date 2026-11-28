"""P2 assessment creation and retrieval endpoints."""

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from lectoria.application.analyze_evidence import AnalyzeEvidence, StudentNotFoundError
from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import AssessmentRead, EvidenceKind
from lectoria.infrastructure.assessment_repository import AssessmentRepository
from lectoria.infrastructure.evidence_files import InvalidEvidenceFile, validate_upload
from lectoria.infrastructure.evidence_storage import LocalEvidenceStorage
from lectoria.infrastructure.gemini_evidence import (
    GeminiEvidenceAdapter,
    GeminiProcessingError,
)

router = APIRouter(tags=["assessments"])


def get_repository(request: Request) -> AssessmentRepository:
    return AssessmentRepository(request.app.state.db_engine)


def get_analyze_evidence(request: Request) -> AnalyzeEvidence:
    settings = request.app.state.settings
    return AnalyzeEvidence(
        analyzer=GeminiEvidenceAdapter(settings),
        repository=get_repository(request),
        storage=LocalEvidenceStorage(settings.evidence_dir),
    )


@router.post("/assessments", response_model=AssessmentRead, status_code=201)
async def create_assessment(
    request: Request,
    student_id: Annotated[UUID, Form()],
    use_case: Annotated[AnalyzeEvidence, Depends(get_analyze_evidence)],
    text: Annotated[str | None, Form()] = None,
    teacher_context: Annotated[str | None, Form(max_length=2000)] = None,
    task_instructions: Annotated[str | None, Form(max_length=2000)] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> AssessmentRead:
    settings = request.app.state.settings
    evidence: list[EvidenceInput] = []
    if any(
        "\x00" in value for value in (text, teacher_context, task_instructions) if value
    ):
        raise HTTPException(422, "Text fields contain unsupported characters")
    if text is not None:
        if not text.strip():
            raise HTTPException(422, "Text evidence must not be blank")
        if (
            len(text) > 20_000
            or len(text.encode("utf-8")) > settings.max_evidence_bytes
        ):
            raise HTTPException(413, "Text evidence exceeds the size limit")
        evidence.append(
            EvidenceInput(
                id=uuid4(), kind=EvidenceKind.TEXT, media_type="text/plain", text=text
            )
        )
    if len(evidence) + len(files or []) > 5:
        raise HTTPException(422, "At most five evidence items are allowed")
    for upload in files or []:
        try:
            data = await upload.read(settings.max_evidence_bytes + 1)
            validated = validate_upload(
                filename=upload.filename,
                declared_type=upload.content_type,
                data=data,
                max_bytes=settings.max_evidence_bytes,
            )
        except InvalidEvidenceFile as exc:
            raise HTTPException(exc.status_code, str(exc)) from None
        finally:
            await upload.close()
        evidence.append(
            EvidenceInput(
                id=uuid4(),
                kind=validated.kind,
                media_type=validated.media_type,
                data=validated.data,
                extension=validated.extension,
            )
        )
    if not evidence:
        raise HTTPException(422, "At least one evidence item is required")

    try:
        return await run_in_threadpool(
            use_case.execute,
            student_id=student_id,
            evidence=evidence,
            teacher_context=teacher_context,
            task_instructions=task_instructions,
        )
    except StudentNotFoundError:
        raise HTTPException(404, "Student not found") from None
    except GeminiProcessingError as exc:
        status = 503 if exc.code == "quota_error" else 502
        raise HTTPException(status, "Evidence analysis is unavailable") from None
    except SQLAlchemyError:
        raise HTTPException(503, "Database is unavailable") from None
    except OSError:
        raise HTTPException(500, "Evidence storage failed") from None


@router.get("/assessments/{assessment_id}", response_model=AssessmentRead)
def get_assessment(
    assessment_id: UUID,
    repository: Annotated[AssessmentRepository, Depends(get_repository)],
) -> AssessmentRead:
    try:
        result = repository.get(assessment_id)
    except SQLAlchemyError:
        raise HTTPException(503, "Database is unavailable") from None
    if result is None:
        raise HTTPException(404, "Assessment not found")
    return result
