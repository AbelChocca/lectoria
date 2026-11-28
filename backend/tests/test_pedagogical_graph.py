import json
import logging
from pathlib import Path

import pytest
from google.genai.errors import ClientError
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.errors import GraphRecursionError
from test_pedagogical_tools import plan, run_context

from lectoria.agents import pedagogical
from lectoria.agents.pedagogical import (
    PedagogicalAgent,
    WorksheetGenerationError,
    build_tools,
)
from lectoria.infrastructure.config import Settings


class ScriptedModel(BaseChatModel):
    calls: int = 0
    invalid_plan: bool = False
    repeat_search: bool = False

    @property
    def _llm_type(self) -> str:
        return "offline-scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls += 1
        if self.calls == 1:
            message = AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "match_literacy_patterns",
                        "args": {"skill": "fluidez", "pattern": "lectura oral"},
                        "id": "search-1",
                    }
                ],
            )
        elif self.calls == 2:
            if self.repeat_search:
                message = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "match_literacy_patterns",
                            "args": {"skill": "fluidez", "pattern": "lectura oral"},
                            "id": "search-2",
                        }
                    ],
                )
            else:
                args = (
                    {"instructions": "Plan incompleto sin objective"}
                    if self.invalid_plan
                    else plan().model_dump()
                )
                message = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "create_worksheet",
                            "args": args,
                            "id": "worksheet-1",
                        }
                    ],
                )
        else:
            message = AIMessage(content="Ficha terminada")
        return ChatResult(generations=[ChatGeneration(message=message)])


def tool_events(caplog):
    return [
        json.loads(record.message)
        for record in caplog.records
        if record.message.startswith('{"event":"worksheet_tool_result"')
    ]


def test_previous_graph_limit_exhausts_before_completion(tmp_path: Path):
    context = run_context(tmp_path)
    model = ScriptedModel()
    graph = create_agent(
        model=model,
        tools=build_tools(context),
        system_prompt="Prueba local",
        middleware=[
            ModelCallLimitMiddleware(run_limit=3, exit_behavior="error"),
            ToolCallLimitMiddleware(run_limit=3, exit_behavior="error"),
        ],
    )
    with pytest.raises(GraphRecursionError):
        graph.invoke(
            {"messages": [{"role": "user", "content": "prueba ficticia"}]},
            config={"recursion_limit": 8},
        )
    assert model.calls == 2
    assert context.rendered is False


def test_limit_16_completes_both_tools_and_final_response(
    monkeypatch, caplog, tmp_path: Path
):
    context = run_context(tmp_path)
    model = ScriptedModel()
    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: model)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        result = PedagogicalAgent(settings).run(context)
    assert result == plan()
    assert model.calls == 3
    assert context.destination.is_file()
    events = tool_events(caplog)
    assert [(item["tool"], item["outcome"]) for item in events] == [
        ("match_literacy_patterns", "success"),
        ("create_worksheet", "success"),
    ]
    assert events[0]["result_count"] == 1
    assert events[0]["direct_count"] == 1
    assert "Estudiante ficticio" not in caplog.text
    assert "Lectura oral diaria" not in caplog.text


def test_empty_retrieval_stops_without_another_model_call(
    monkeypatch, caplog, tmp_path: Path
):
    context = run_context(tmp_path, [])
    model = ScriptedModel()
    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: model)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            PedagogicalAgent(settings).run(context)
    assert caught.value.code == "references_required"
    assert model.calls == 1
    assert context.destination.exists() is False
    assert tool_events(caplog)[0]["outcome"] == "empty"


def test_invalid_plan_stops_without_model_retry(monkeypatch, caplog, tmp_path: Path):
    context = run_context(tmp_path)
    model = ScriptedModel(invalid_plan=True)
    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: model)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            PedagogicalAgent(settings).run(context)
    assert caught.value.code == "invalid_plan"
    assert model.calls == 2
    assert context.destination.exists() is False
    assert [(item["tool"], item["outcome"]) for item in tool_events(caplog)] == [
        ("match_literacy_patterns", "success"),
        ("create_worksheet", "error"),
    ]


def test_rag_quota_error_keeps_category_and_stops_graph(
    monkeypatch, caplog, tmp_path: Path
):
    context = run_context(tmp_path)

    class QuotaRetriever:
        calls = 0

        def search(self, *args, **kwargs):
            self.calls += 1
            raise ClientError(429, {"error": {"message": "synthetic quota"}})

    retriever = QuotaRetriever()
    context.retriever = retriever
    model = ScriptedModel()
    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: model)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            PedagogicalAgent(settings).run(context)
    assert caught.value.code == "quota_error"
    assert model.calls == 1
    assert retriever.calls == 1
    assert tool_events(caplog)[-1]["code"] == "quota_error"


def test_repeat_search_stops_without_second_retrieval(caplog, tmp_path: Path):
    context = run_context(tmp_path)
    match, _ = build_tools(context)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
        with pytest.raises(WorksheetGenerationError) as caught:
            match.invoke({"skill": " Fluidez ", "pattern": "LECTURA ORAL"})
    assert caught.value.code == "duplicate_search"
    assert len(context.retriever.calls) == 1
    assert [item["outcome"] for item in tool_events(caplog)] == [
        "success",
        "duplicate",
        "error",
    ]


def test_second_distinct_search_is_bounded(caplog, tmp_path: Path):
    context = run_context(tmp_path)
    match, _ = build_tools(context)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        match.invoke({"skill": "fluidez", "pattern": "lectura oral"})
        with pytest.raises(WorksheetGenerationError) as caught:
            match.invoke({"skill": "escritura", "pattern": "raíces morfológicas"})
    assert caught.value.code == "search_limit"
    assert len(context.retriever.calls) == 1
    assert [item["outcome"] for item in tool_events(caplog)] == [
        "success",
        "extra",
        "error",
    ]


def test_repeated_search_in_graph_does_not_loop(monkeypatch, caplog, tmp_path: Path):
    context = run_context(tmp_path)
    model = ScriptedModel(repeat_search=True)
    monkeypatch.setattr(pedagogical, "ChatGoogleGenerativeAI", lambda **_kwargs: model)
    settings = Settings(_env_file=None, env="test", google_api_key="synthetic-key")
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with pytest.raises(WorksheetGenerationError) as caught:
            PedagogicalAgent(settings).run(context)
    assert caught.value.code == "duplicate_search"
    assert model.calls == 2
    assert len(context.retriever.calls) == 1
    assert context.destination.exists() is False
