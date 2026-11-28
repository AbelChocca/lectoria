"""P2 assessment creation and retrieval endpoints."""

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from lectoria.agents.pedagogical import WorksheetGenerationError
from lectoria.application.analyze_evidence import AnalyzeEvidence, StudentNotFoundError
from lectoria.application.generate_worksheet import GenerateWorksheet, private_pdf_path
from lectoria.domain.evidence import EvidenceInput
from lectoria.domain.schemas import (
    AssessmentConfirm,
    AssessmentRead,
    EvidenceKind,
    WorksheetRead,
)
from lectoria.infrastructure.assessment_repository import AssessmentRepository
from lectoria.infrastructure.evidence_files import InvalidEvidenceFile, validate_upload
from lectoria.infrastructure.evidence_storage import LocalEvidenceStorage
from lectoria.infrastructure.gemini_evidence import (
    GeminiEvidenceAdapter,
    GeminiProcessingError,
)
from lectoria.infrastructure.worksheet_pdf import validate_worksheet_pdf
from lectoria.infrastructure.worksheet_repository import WorksheetRepository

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


def get_worksheet_repository(request: Request) -> WorksheetRepository:
    return WorksheetRepository(request.app.state.db_engine)


def get_generate_worksheet(request: Request) -> GenerateWorksheet:
    return GenerateWorksheet(
        settings=request.app.state.settings,
        assessments=get_repository(request),
        worksheets=get_worksheet_repository(request),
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


@router.post("/assessments/{assessment_id}/confirm", response_model=AssessmentRead)
def confirm_assessment(
    assessment_id: UUID,
    review: AssessmentConfirm,
    repository: Annotated[AssessmentRepository, Depends(get_repository)],
) -> AssessmentRead:
    try:
        return repository.confirm(assessment_id, review)
    except LookupError:
        raise HTTPException(404, "Assessment not found") from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    except SQLAlchemyError:
        raise HTTPException(503, "Database is unavailable") from None


@router.post("/assessments/{assessment_id}/worksheet", response_model=WorksheetRead)
async def create_worksheet(
    assessment_id: UUID,
    use_case: Annotated[GenerateWorksheet, Depends(get_generate_worksheet)],
) -> WorksheetRead:
    try:
        return await run_in_threadpool(use_case.execute, assessment_id)
    except LookupError:
        raise HTTPException(404, "Assessment not found") from None
    except WorksheetGenerationError as exc:
        status = {
            "not_confirmed": 409,
            "no_findings": 422,
            "generation_in_progress": 409,
            "reservation_lost": 409,
            "references_required": 422,
            "invalid_references": 422,
            "invalid_plan": 502,
            "pdf_error": 502,
            "clinical_claim": 502,
            "timeout": 504,
            "quota_error": 429,
            "authentication_error": 503,
        }.get(exc.code, 502)
        raise HTTPException(
            status, f"Worksheet generation failed: {exc.code}"
        ) from None
    except (SQLAlchemyError, OSError):
        raise HTTPException(503, "Worksheet generation is unavailable") from None
    except Exception:
        raise HTTPException(502, "Worksheet generation failed") from None


@router.post(
    "/worksheets/{worksheet_id}/submissions",
    response_model=AssessmentRead,
    status_code=201,
)
async def submit_worksheet(
    worksheet_id: UUID,
    request: Request,
    file: Annotated[UploadFile, File()],
    use_case: Annotated[AnalyzeEvidence, Depends(get_analyze_evidence)],
    assessments: Annotated[AssessmentRepository, Depends(get_repository)],
    worksheets: Annotated[WorksheetRepository, Depends(get_worksheet_repository)],
    teacher_observations: Annotated[str | None, Form(max_length=2000)] = None,
) -> AssessmentRead:
    """Reanalyze a completed image and link its new assessment to the source."""
    if teacher_observations and "\x00" in teacher_observations:
        raise HTTPException(422, "Text fields contain unsupported characters")
    try:
        ready = await run_in_threadpool(worksheets.get_ready, worksheet_id)
        if ready is None:
            raise HTTPException(404, "Worksheet not found")
        worksheet, _ = ready
        parent = await run_in_threadpool(assessments.get, worksheet.assessment_id)
        if parent is None:
            raise HTTPException(404, "Source assessment not found")
    except SQLAlchemyError:
        raise HTTPException(503, "Database is unavailable") from None

    settings = request.app.state.settings
    try:
        data = await file.read(settings.max_evidence_bytes + 1)
        validated = validate_upload(
            filename=file.filename,
            declared_type=file.content_type,
            data=data,
            max_bytes=settings.max_evidence_bytes,
        )
        if validated.kind != EvidenceKind.IMAGE:
            raise HTTPException(415, "Completed worksheets must be JPG or PNG")
    except InvalidEvidenceFile as exc:
        raise HTTPException(exc.status_code, str(exc)) from None
    finally:
        await file.close()
    try:
        return await run_in_threadpool(
            use_case.execute,
            student_id=parent.student_id,
            parent_assessment_id=parent.id,
            evidence=[
                EvidenceInput(
                    id=uuid4(),
                    kind=EvidenceKind.WORKSHEET,
                    media_type=validated.media_type,
                    data=validated.data,
                    extension=validated.extension,
                )
            ],
            teacher_context=teacher_observations,
            task_instructions=None,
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


@router.get("/worksheets/{worksheet_id}/download")
def download_worksheet(
    worksheet_id: UUID,
    request: Request,
    repository: Annotated[WorksheetRepository, Depends(get_worksheet_repository)],
) -> FileResponse:
    try:
        found = repository.get_ready(worksheet_id)
        if found is None:
            raise HTTPException(404, "Worksheet not found")
        _, path = found
        safe_path = private_pdf_path(path, request.app.state.settings.worksheet_dir)
        validate_worksheet_pdf(safe_path, str(worksheet_id))
    except FileNotFoundError:
        raise HTTPException(503, "Worksheet PDF is unavailable") from None
    except OSError:
        raise HTTPException(503, "Worksheet PDF is invalid") from None
    except SQLAlchemyError:
        raise HTTPException(503, "Database is unavailable") from None
    return FileResponse(
        safe_path,
        media_type="application/pdf",
        filename=f"lectoria-ficha-{worksheet_id}.pdf",
    )
