"""Coordinates confirmed findings, scientific retrieval, agent and PDF persistence."""

import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path
from uuid import UUID

from lectoria.agents.pedagogical import (
    PedagogicalAgent,
    ToolRun,
    WorksheetGenerationError,
)
from lectoria.application.scientific_retriever import ScientificKnowledgeRetriever
from lectoria.domain.schemas import WorksheetRead
from lectoria.infrastructure.assessment_repository import AssessmentRepository
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.knowledge_errors import error_category
from lectoria.infrastructure.knowledge_store import build_knowledge_store
from lectoria.infrastructure.safe_logging import Stage, log_p3_failure
from lectoria.infrastructure.worksheet_pdf import WorksheetPdfRenderer
from lectoria.infrastructure.worksheet_repository import (
    ReservationLostError,
    WorksheetRepository,
    worksheet_id_for,
)


class GenerateWorksheet:
    def __init__(
        self,
        settings: Settings,
        assessments: AssessmentRepository,
        worksheets: WorksheetRepository,
        *,
        retriever: ScientificKnowledgeRetriever | None = None,
        agent: PedagogicalAgent | None = None,
        renderer: WorksheetPdfRenderer | None = None,
    ) -> None:
        self.settings = settings
        self.assessments = assessments
        self.worksheets = worksheets
        self.retriever = retriever
        self.agent = agent or PedagogicalAgent(settings)
        self.renderer = renderer or WorksheetPdfRenderer()

    def execute(self, assessment_id: UUID) -> WorksheetRead:
        deadline = time.monotonic() + self.settings.worksheet_timeout_seconds
        assessment = self.assessments.get(assessment_id)
        if assessment is None:
            raise LookupError("Assessment not found")
        if assessment.status != "confirmed":
            raise WorksheetGenerationError("not_confirmed")
        if not assessment.findings:
            raise WorksheetGenerationError("no_findings")
        reservation, existing, name, grade, token = self.worksheets.reserve(
            assessment_id
        )
        if reservation == "ready":
            assert existing is not None
            return existing
        if reservation == "busy":
            raise WorksheetGenerationError("generation_in_progress")
        assert token is not None

        worksheet_id = worksheet_id_for(assessment_id)
        root = self.settings.worksheet_dir.resolve()
        temporary = root / f".{worksheet_id}.{token}.tmp.pdf"
        final = root / f"{worksheet_id}.{token}.pdf"
        context: ToolRun | None = None
        stage: Stage = "rag"
        try:
            if time.monotonic() >= deadline:
                raise WorksheetGenerationError("timeout")
            retriever = self.retriever or ScientificKnowledgeRetriever(
                build_knowledge_store(self.settings),
                default_top_k=self.settings.rag_top_k,
            )
            context = ToolRun(
                assessment=assessment,
                worksheet_id=worksheet_id,
                student_name=name,
                grade_level=grade,
                destination=temporary,
                retriever=retriever,
                renderer=self.renderer,
                deadline=deadline,
            )
            context.check_deadline()
            stage = "agent"
            pool = ThreadPoolExecutor(max_workers=1)
            try:
                future = pool.submit(self.agent.run, context)
                future.add_done_callback(
                    lambda _finished: (
                        temporary.unlink(missing_ok=True)
                        if context.cancelled.is_set()
                        else None
                    )
                )
                plan = future.result(timeout=max(0, deadline - time.monotonic()))
            except FutureTimeout:
                context.cancelled.set()
                future.cancel()
                raise WorksheetGenerationError("timeout") from None
            finally:
                pool.shutdown(wait=False, cancel_futures=True)
            context.check_deadline()
            if not temporary.is_file():
                raise WorksheetGenerationError("pdf_error")
            stage = "pdf"
            try:
                return self.worksheets.complete(
                    assessment_id,
                    token,
                    plan,
                    temporary,
                    final,
                    context.deadline,
                )
            except ReservationLostError as exc:
                raise WorksheetGenerationError("reservation_lost") from exc
            except TimeoutError as exc:
                raise WorksheetGenerationError("timeout") from exc
            except OSError as exc:
                raise WorksheetGenerationError("pdf_error") from exc
        except Exception as exc:
            code = (
                exc.code
                if isinstance(exc, WorksheetGenerationError)
                else error_category(exc)
            )
            log_p3_failure(stage, exc, assessment_id=assessment_id, code=code)
            if context is not None:
                context.cancelled.set()
            temporary.unlink(missing_ok=True)
            try:
                self.worksheets.fail(assessment_id, token)
            except ReservationLostError:
                # A newer attempt owns this assessment; its state is untouched.
                pass
            raise


def private_pdf_path(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()) or not resolved.is_file():
        raise FileNotFoundError("Worksheet PDF is unavailable")
    return resolved
