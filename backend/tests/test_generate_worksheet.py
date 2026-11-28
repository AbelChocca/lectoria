import json
import logging
import os
import time
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import UTC, datetime
from pathlib import Path
from threading import Event, Lock, Thread
from uuid import uuid4

import pytest
from google.genai.errors import ClientError
from httpx import ReadTimeout
from test_pedagogical_tools import evidence, plan, run_context

from lectoria.agents import pedagogical
from lectoria.agents.pedagogical import (
    PedagogicalAgent,
    WorksheetGenerationError,
)
from lectoria.application import generate_worksheet as module
from lectoria.application.generate_worksheet import GenerateWorksheet
from lectoria.domain.schemas import WorksheetRead
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.worksheet_pdf import (
    WorksheetPdfRenderer,
    validate_worksheet_pdf,
)
from lectoria.infrastructure.worksheet_repository import (
    ReservationLostError,
    worksheet_id_for,
)


def test_agent_invokes_real_tools_with_bounded_calls(monkeypatch, tmp_path):
    context = run_context(tmp_path)
    settings = Settings(_env_file=None, env="test", google_api_key="test-key")
    seen = {}

    def fake_model(**kwargs):
        seen["model"] = kwargs
        return object()

    class FakeGraph:
        def __init__(self, tools):
            self.tools = tools

        def invoke(self, message, config):
            assert config["recursion_limit"] == 16
            self.tools[0].invoke({"skill": "fluidez", "pattern": "lectura oral"})
            self.tools[1].invoke({"plan_json": plan().model_dump_json()})

    def fake_create_agent(*, model, tools, system_prompt, middleware):
        seen["middleware"] = middleware
        assert "diagnostiques" in system_prompt
        return FakeGraph(tools)

    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", fake_model)
    monkeypatch.setattr(pedagogical, "create_agent", fake_create_agent)
    assert PedagogicalAgent(settings).run(context) == plan()
    assert "temperature" not in seen["model"]
    assert seen["model"]["timeout"] <= 40.0
    assert seen["model"]["max_retries"] == 0
    assert len(seen["middleware"]) == 2
    assert [item.run_limit for item in seen["middleware"]] == [3, 3]


def test_plato_pato_recovers_from_empty_skill_and_creates_pdf(monkeypatch, tmp_path):
    context = run_context(tmp_path)
    context.assessment.findings[0] = context.assessment.findings[0].model_copy(
        update={
            "category": "omisión de letras",
            "observation": "Escribió pato por plato",
            "supporting_excerpt": "pato",
            "comparison_to_reference": True,
            "reference_excerpt": "plato",
        }
    )
    direct = evidence().model_copy(
        update={
            "id": "PLOS2020-05",
            "skills": ["ortografía"],
            "topic": "ortografía y dictado",
        }
    )

    class Retriever:
        def __init__(self):
            self.calls = []

        def search(self, query, *, skill=None, limit=5):
            self.calls.append((query, skill))
            return [direct] if skill is None or skill == "ortografía" else []

    context.retriever = Retriever()
    settings = Settings(_env_file=None, env="test", google_api_key="test-key")

    class Graph:
        def __init__(self, tools):
            self.tools = tools

        def invoke(self, *_args, **_kwargs):
            self.tools[0].invoke(
                {"skill": "escritura con omisiones", "pattern": "pato por plato"}
            )
            # Simulate Gemini stopping before create_worksheet.

    monkeypatch.setattr(
        pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: object()
    )
    monkeypatch.setattr(
        pedagogical, "create_agent", lambda **kwargs: Graph(kwargs["tools"])
    )
    result = PedagogicalAgent(settings).run(context)
    assert result.source_ids == ["PLOS2020-05"]
    assert len(result.objective) <= 120
    assert len(result.instructions) <= 180
    joined_prompts = " ".join(ex.prompt.lower() for ex in result.exercises)
    assert "pl" in joined_prompts
    assert "plato" in joined_prompts
    assert "oración" in joined_prompts
    for unrelated in ("tilde", "mayúscula", "puntuación"):
        assert unrelated not in joined_prompts
    assert result.exercises[0].expected_answer == "plato"
    assert context.retriever.calls[0] == ("pato por plato", "ortografía")
    assert context.destination.is_file()
    with __import__("pymupdf").open(context.destination) as pdf:
        content = "\n".join(page.get_text() for page in pdf)
        assert "Nuestro reto de hoy:" in content
        assert "PLOS2020-05" not in content


@pytest.mark.parametrize(
    ("provider_error", "code"),
    [
        (ClientError(429, {"error": {"message": "synthetic quota"}}), "quota_error"),
        (ReadTimeout("synthetic timeout"), "timeout"),
    ],
)
def test_agent_maps_provider_errors_without_external_calls(
    monkeypatch, tmp_path, provider_error, code
):
    context = run_context(tmp_path)
    settings = Settings(_env_file=None, env="test", google_api_key="test-key")

    class FailingGraph:
        def invoke(self, *_args, **_kwargs):
            raise provider_error

    monkeypatch.setattr(
        pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: object()
    )
    monkeypatch.setattr(pedagogical, "create_agent", lambda **_kwargs: FailingGraph())
    with pytest.raises(WorksheetGenerationError) as caught:
        PedagogicalAgent(settings).run(context)
    assert caught.value.code == code


def test_rag_quota_error_survives_tool_error_message(monkeypatch, tmp_path):
    context = run_context(tmp_path)
    settings = Settings(_env_file=None, env="test", google_api_key="test-key")

    class FailingRetriever:
        def search(self, *args, **kwargs):
            raise ClientError(429, {"error": {"message": "synthetic quota"}})

    class ToolErrorGraph:
        def __init__(self, tools):
            self.tools = tools

        def invoke(self, *_args, **_kwargs):
            try:
                self.tools[0].invoke({"skill": "fluidez", "pattern": "lectura oral"})
            except WorksheetGenerationError:
                pass

    context.retriever = FailingRetriever()
    monkeypatch.setattr(
        pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: object()
    )
    monkeypatch.setattr(
        pedagogical, "create_agent", lambda **kwargs: ToolErrorGraph(kwargs["tools"])
    )
    with pytest.raises(WorksheetGenerationError) as caught:
        PedagogicalAgent(settings).run(context)
    assert caught.value.code == "quota_error"


class FakeAssessments:
    def __init__(self, assessment):
        self.assessment = assessment

    def get(self, assessment_id):
        return self.assessment if assessment_id == self.assessment.id else None


class FakeWorksheets:
    def __init__(self, assessment_id):
        self.assessment_id = assessment_id
        self.state = None
        self.result = None
        self.failures = 0
        self.token = None
        self.lock = Lock()

    def reserve(self, assessment_id):
        with self.lock:
            if self.state == "ready":
                return "ready", self.result, "Alias ficticio", "3.º", None
            if self.state == "pending":
                return "busy", None, "", "", None
            self.state = "pending"
            self.token = uuid4()
            return "reserved", None, "Alias ficticio", "3.º", self.token

    def complete(self, assessment_id, token, plan_value, temporary, final, deadline):
        with self.lock:
            if self.state != "pending" or token != self.token:
                raise ReservationLostError
            validate_worksheet_pdf(temporary, str(worksheet_id_for(assessment_id)))
            os.replace(temporary, final)
            self.state = "ready"
            self.path = final
            self.result = WorksheetRead(
                id=worksheet_id_for(assessment_id),
                assessment_id=assessment_id,
                status="ready",
                created_at=datetime.now(UTC),
                plan=plan_value,
            )
            return self.result

    def fail(self, assessment_id, token):
        with self.lock:
            if self.state != "pending" or token != self.token:
                raise ReservationLostError
            self.failures += 1
            self.state = "failed"


class FakeAgent:
    def __init__(self, error=None):
        self.calls = 0
        self.error = error

    def run(self, context):
        self.calls += 1
        if self.error:
            raise self.error
        match, create = pedagogical.build_tools(context)
        match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
        create.invoke({"plan_json": plan().model_dump_json()})
        return context.plan


def use_case(tmp_path: Path, error=None):
    context = run_context(tmp_path)
    worksheets = FakeWorksheets(context.assessment.id)
    agent = FakeAgent(error)
    settings = Settings(
        _env_file=None,
        env="test",
        worksheet_dir=tmp_path,
    )
    return (
        GenerateWorksheet(
            settings,
            FakeAssessments(context.assessment),
            worksheets,
            retriever=context.retriever,
            agent=agent,
        ),
        context.assessment.id,
        worksheets,
        agent,
    )


def test_generation_is_idempotent(tmp_path):
    service, assessment_id, worksheets, agent = use_case(tmp_path)
    first = service.execute(assessment_id)
    second = service.execute(assessment_id)
    assert first == second
    assert agent.calls == 1
    assert worksheets.failures == 0
    assert worksheets.path.is_file()


@pytest.mark.parametrize(
    "error",
    [
        WorksheetGenerationError("quota_error"),
        WorksheetGenerationError("references_required"),
        OSError("synthetic PDF failure"),
    ],
)
def test_failures_leave_recoverable_state(tmp_path, error):
    service, assessment_id, worksheets, _ = use_case(tmp_path, error)
    with pytest.raises(type(error)):
        service.execute(assessment_id)
    assert worksheets.state == "failed"
    assert worksheets.failures == 1
    assert not list(tmp_path.glob(f"{worksheet_id_for(assessment_id)}.*.pdf"))
    service.agent = FakeAgent()
    assert service.execute(assessment_id).status == "ready"


def test_unconfirmed_assessment_never_reserves(tmp_path):
    service, assessment_id, worksheets, agent = use_case(tmp_path)
    service.assessments.assessment = service.assessments.assessment.model_copy(
        update={"status": "awaiting_confirmation"}
    )
    with pytest.raises(WorksheetGenerationError, match="not_confirmed"):
        service.execute(assessment_id)
    assert worksheets.state is None
    assert agent.calls == 0


def test_zero_confirmed_findings_never_reserves(tmp_path):
    service, assessment_id, worksheets, agent = use_case(tmp_path)
    service.assessments.assessment = service.assessments.assessment.model_copy(
        update={"findings": []}
    )
    with pytest.raises(WorksheetGenerationError, match="no_findings"):
        service.execute(assessment_id)
    assert worksheets.state is None
    assert agent.calls == 0


def test_total_timeout_marks_failed(monkeypatch, tmp_path):
    service, assessment_id, worksheets, _ = use_case(tmp_path)

    class Future:
        def add_done_callback(self, callback):
            self.callback = callback

        def result(self, timeout):
            raise FutureTimeout

        def cancel(self):
            return True

    class Pool:
        def __init__(self, max_workers):
            pass

        def submit(self, fn, context):
            return Future()

        def shutdown(self, **kwargs):
            pass

    monkeypatch.setattr(module, "ThreadPoolExecutor", Pool)
    with pytest.raises(WorksheetGenerationError, match="timeout"):
        service.execute(assessment_id)
    assert worksheets.state == "failed"


def test_concurrent_clicks_use_one_reservation(tmp_path):
    service, assessment_id, worksheets, _ = use_case(tmp_path)
    entered, release = Event(), Event()

    class BlockingAgent(FakeAgent):
        def run(self, context):
            entered.set()
            assert release.wait(3)
            return super().run(context)

    service.agent = BlockingAgent()
    completed = []
    worker = Thread(target=lambda: completed.append(service.execute(assessment_id)))
    worker.start()
    assert entered.wait(3)
    with pytest.raises(WorksheetGenerationError, match="generation_in_progress"):
        service.execute(assessment_id)
    release.set()
    worker.join(3)
    assert len(completed) == 1
    assert worksheets.state == "ready"
    assert service.agent.calls == 1


def test_late_worker_cannot_publish_or_delete_retry(monkeypatch, tmp_path):
    service, assessment_id, worksheets, _ = use_case(tmp_path)
    release, finished = Event(), Event()

    class LateAgent:
        def run(self, context):
            assert release.wait(3)
            WorksheetPdfRenderer().render(
                plan(),
                destination=context.destination,
                worksheet_id=str(context.worksheet_id),
                student_name=context.student_name,
                grade_level=context.grade_level,
                session_date=datetime.now(UTC).date(),
                sources={"IES2016-04": evidence()},
            )
            return plan()

    class LateFuture:
        def __init__(self, fn, context):
            self.callbacks = []

            def work():
                try:
                    fn(context)
                finally:
                    for callback in self.callbacks:
                        callback(self)
                    finished.set()

            self.thread = Thread(target=work)
            self.thread.start()

        def add_done_callback(self, callback):
            self.callbacks.append(callback)

        def result(self, timeout):
            raise FutureTimeout

        def cancel(self):
            return False

    class LatePool:
        def __init__(self, max_workers):
            pass

        def submit(self, fn, context):
            return LateFuture(fn, context)

        def shutdown(self, **kwargs):
            pass

    service.agent = LateAgent()
    original_pool = module.ThreadPoolExecutor
    monkeypatch.setattr(module, "ThreadPoolExecutor", LatePool)
    with pytest.raises(WorksheetGenerationError, match="timeout"):
        service.execute(assessment_id)
    assert worksheets.state == "failed"

    monkeypatch.setattr(module, "ThreadPoolExecutor", original_pool)
    service.agent = FakeAgent()
    service.execute(assessment_id)
    final_path = worksheets.path
    original_bytes = final_path.read_bytes()
    release.set()
    assert finished.wait(3)
    assert final_path.read_bytes() == original_bytes
    assert not list(tmp_path.glob("*.tmp.pdf"))


def test_invalid_pdf_is_recoverable(tmp_path):
    service, assessment_id, worksheets, _ = use_case(tmp_path)

    class InvalidPdfAgent:
        def run(self, context):
            context.destination.write_bytes(b"%PDF-1.4\ninvalid")
            return plan()

    service.agent = InvalidPdfAgent()
    with pytest.raises(WorksheetGenerationError, match="pdf_error"):
        service.execute(assessment_id)
    assert worksheets.state == "failed"
    assert not list(tmp_path.glob("*.pdf"))


def test_use_case_logs_original_type_without_sensitive_message(caplog, tmp_path):
    service, assessment_id, worksheets, _ = use_case(
        tmp_path, RuntimeError("private student response and synthetic key")
    )
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(RuntimeError):
            service.execute(assessment_id)
    entries = [
        json.loads(record.message)
        for record in caplog.records
        if record.message.startswith('{"event":"worksheet_generation_failed"')
    ]
    assert entries[-1]["stage"] == "agent"
    assert entries[-1]["exception_type"] == "RuntimeError"
    assert entries[-1]["traceback"][0]["frames"]
    assert "private student response" not in caplog.text
    assert worksheets.state == "failed"


def test_call_timeout_respects_remaining_deadline(monkeypatch, tmp_path):
    context = run_context(tmp_path)
    context.deadline = time.monotonic() + 12.0
    settings = Settings(_env_file=None, env="test", google_api_key="test-key")
    seen = {}

    def fake_model(**kwargs):
        seen.update(kwargs)
        return object()

    class FakeGraph:
        def __init__(self, tools):
            self.tools = tools

        def invoke(self, *_args, **_kwargs):
            self.tools[0].invoke({"skill": "fluidez", "pattern": "lectura oral"})
            self.tools[1].invoke(plan().model_dump())

    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", fake_model)
    monkeypatch.setattr(
        pedagogical, "create_agent", lambda **kwargs: FakeGraph(kwargs["tools"])
    )
    PedagogicalAgent(settings).run(context)
    assert 1.0 <= seen["timeout"] <= 12.5
    assert seen["max_retries"] == 0


def test_read_timeout_after_direct_references_uses_deterministic_fallback(
    monkeypatch, tmp_path
):
    context = run_context(tmp_path)
    settings = Settings(_env_file=None, env="test", google_api_key="test-key")

    class TimeoutAfterRagGraph:
        def __init__(self, tools):
            self.tools = tools

        def invoke(self, *_args, **_kwargs):
            self.tools[0].invoke({"skill": "fluidez", "pattern": "lectura oral"})
            raise ReadTimeout("synthetic second-call timeout")

    monkeypatch.setattr(
        pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: object()
    )
    monkeypatch.setattr(
        pedagogical,
        "create_agent",
        lambda **kwargs: TimeoutAfterRagGraph(kwargs["tools"]),
    )
    result = PedagogicalAgent(settings).run(context)
    assert result.source_ids == ["IES2016-04"]
    assert context.destination.is_file()


def test_read_timeout_before_references_marks_failed_and_retries_cleanly(
    monkeypatch, tmp_path
):
    context = run_context(tmp_path)
    worksheets = FakeWorksheets(context.assessment.id)
    settings = Settings(
        _env_file=None,
        env="test",
        google_api_key="test-key",
        worksheet_dir=tmp_path,
    )
    attempts = 0

    class SlowThenHealthyGraph:
        def __init__(self, tools):
            self.tools = tools

        def invoke(self, *_args, **_kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise ReadTimeout("synthetic Gemini timeout")
            self.tools[0].invoke({"skill": "fluidez", "pattern": "lectura oral"})
            self.tools[1].invoke(plan().model_dump())

    monkeypatch.setattr(
        pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: object()
    )
    monkeypatch.setattr(
        pedagogical,
        "create_agent",
        lambda **kwargs: SlowThenHealthyGraph(kwargs["tools"]),
    )
    service = GenerateWorksheet(
        settings,
        FakeAssessments(context.assessment),
        worksheets,
        retriever=context.retriever,
    )
    with pytest.raises(WorksheetGenerationError, match="timeout"):
        service.execute(context.assessment.id)
    assert worksheets.state == "failed"
    assert worksheets.failures == 1
    assert not list(tmp_path.glob("*.pdf"))

    ready = service.execute(context.assessment.id)
    assert ready.status == "ready"
    assert worksheets.state == "ready"
    assert attempts == 2
    pdfs = list(tmp_path.glob(f"{worksheet_id_for(context.assessment.id)}.*.pdf"))
    assert len(pdfs) == 1
