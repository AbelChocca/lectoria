import json
import logging
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from google.genai.errors import ClientError
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_postgres import PGVector
from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB, dialect
from test_pedagogical_tools import evidence, plan, run_context

from lectoria.agents import pedagogical
from lectoria.agents.pedagogical import (
    PedagogicalAgent,
    WorksheetGenerationError,
    build_tools,
)
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.knowledge_errors import error_category
from lectoria.infrastructure.knowledge_loader import filter_key
from lectoria.infrastructure.safe_logging import log_p3_failure


def events(caplog):
    return [
        json.loads(record.message)
        for record in caplog.records
        if record.message.startswith('{"event":"worksheet_generation_failed"')
    ]


def test_structured_log_excludes_exception_message_and_locals(caplog):
    private_text = "GOOGLE_API_KEY=synthetic-secret, respuesta del estudiante"

    def fail():
        raise RuntimeError(private_text)

    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        try:
            fail()
        except RuntimeError as exc:
            log_p3_failure("agent", exc, assessment_id=uuid4())
    entry = events(caplog)[0]
    assert entry["stage"] == "agent"
    assert entry["exception_type"] == "RuntimeError"
    assert entry["traceback"][0]["frames"]
    assert private_text not in caplog.text
    assert "synthetic-secret" not in caplog.text
    assert "respuesta del estudiante" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_agent_keeps_original_cause_and_logs_safe_stage(monkeypatch, caplog, tmp_path):
    context = run_context(tmp_path)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    original = RuntimeError("private prompt and key")

    class FailingGraph:
        def invoke(self, *_args, **_kwargs):
            raise original

    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", lambda **_kw: object())
    monkeypatch.setattr(pedagogical, "create_agent", lambda **_kw: FailingGraph())
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            PedagogicalAgent(settings).run(context)
    assert caught.value.code == "external_operation_error"
    assert caught.value.__cause__ is original
    assert events(caplog)[-1]["stage"] == "agent"
    assert "private prompt and key" not in caplog.text


def test_rag_and_pdf_log_original_exception_types(monkeypatch, caplog, tmp_path):
    context = run_context(tmp_path)

    class FailingRetriever:
        def search(self, *args, **kwargs):
            raise RuntimeError("private RAG input")

    context.retriever = FailingRetriever()
    match, _ = build_tools(context)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    assert caught.value.__cause__ is not None
    assert events(caplog)[-1]["stage"] == "rag"
    assert "private RAG input" not in caplog.text

    class FailingRenderer:
        def render(self, *_args, **_kwargs):
            raise OSError("private PDF content")

    context = run_context(tmp_path)
    context.retriever = type(
        "Retriever", (), {"search": lambda *a, **k: [evidence()]}
    )()
    context.renderer = FailingRenderer()
    match, create = build_tools(context)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
        with pytest.raises(WorksheetGenerationError) as caught:
            create.invoke({"plan_json": plan().model_dump_json()})
    assert caught.value.__cause__ is not None
    assert events(caplog)[-1]["stage"] == "pdf"
    assert "private PDF content" not in caplog.text


def test_real_gemini_tool_schema_compiles_offline(tmp_path: Path):
    model = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        google_api_key="synthetic-test-key",
        vertexai=False,
        timeout=20,
        max_retries=1,
    )
    tools = build_tools(run_context(tmp_path))
    graph = create_agent(model=model, tools=tools, system_prompt="Prueba local")
    assert graph is not None
    assert model.bind_tools(tools) is not None
    assert [item.name for item in tools] == [
        "match_literacy_patterns",
        "create_worksheet",
    ]
    assert set(tools[1].args_schema.model_fields) == {
        "objective",
        "instructions",
        "exercises",
        "source_ids",
    }


def test_pgvector_accepts_existing_skill_and_modality_filters():
    store = object.__new__(PGVector)
    store.EmbeddingStore = SimpleNamespace(cmetadata=Column("cmetadata", JSONB))
    filters = {
        filter_key("skill", "fluidez"): True,
        filter_key("modality", "audio"): True,
    }
    clause = store._create_filter_clause(filters)
    sql = str(clause.compile(dialect=dialect()))
    assert sql.count("jsonb_path_match") == 2
    assert " AND " in sql


def test_gemini_constructor_error_has_safe_server_traceback(
    monkeypatch, caplog, tmp_path
):
    context = run_context(tmp_path)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    original = TypeError("synthetic private credential")

    def fail_model(**_kwargs):
        raise original

    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", fail_model)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            PedagogicalAgent(settings).run(context)
    assert caught.value.__cause__ is original
    assert events(caplog)[-1]["stage"] == "gemini"
    assert "synthetic private credential" not in caplog.text


def test_tool_rejection_has_stage_and_no_prompt_text(caplog, tmp_path):
    context = run_context(tmp_path)
    _, create = build_tools(context)
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError, match="references_required"):
            create.invoke({"plan_json": plan().model_dump_json()})
    entry = events(caplog)[-1]
    assert entry["stage"] == "tool"
    assert entry["exception_type"] == "WorksheetGenerationError"
    assert entry["traceback"][0]["frames"]
    assert "Practicar fluidez" not in caplog.text


def test_grouped_provider_error_keeps_quota_category_and_safe_traceback(caplog):
    grouped = ExceptionGroup(
        "private provider payload",
        [ClientError(429, {"error": {"message": "synthetic private key"}})],
    )
    assert error_category(grouped) == "quota_error"
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        log_p3_failure("gemini", grouped, assessment_id=uuid4(), code="quota_error")
    entry = events(caplog)[-1]
    assert [item["exception_type"] for item in entry["traceback"]] == [
        "ExceptionGroup",
        "ClientError",
    ]
    assert "private provider payload" not in caplog.text
    assert "synthetic private key" not in caplog.text


def test_invalid_plan_logs_only_loc_type_count_and_stage_without_values(
    caplog, tmp_path: Path
):
    context = run_context(tmp_path)
    context.retriever = type(
        "Retriever", (), {"search": lambda *a, **k: [evidence()]}
    )()
    match, create = build_tools(context)
    match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
    secret_text = "GOOGLE_API_KEY=synthetic-secret respuesta del estudiante"
    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError, match="invalid_plan"):
            create.invoke(
                {
                    "instructions": secret_text,
                    "source_ids": ["IES2016-04"],
                    "exercises": [
                        {
                            "prompt": secret_text,
                            "response_lines": 1,
                            "source_ids": ["IES2016-04"],
                        }
                    ],
                }
            )
    entry = events(caplog)[-1]
    assert entry["stage"] == "tool"
    assert entry["code"] == "invalid_plan"
    assert entry["error_count"] == 2
    assert entry["validation_errors"] == [
        {"loc": "objective", "type": "missing"},
        {"loc": "exercises.0.response_lines", "type": "greater_than_equal"},
    ]
    assert secret_text not in caplog.text
    assert "synthetic-secret" not in caplog.text
    assert "respuesta del estudiante" not in caplog.text
