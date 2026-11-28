import json
from pathlib import Path
from types import SimpleNamespace

from langchain_core.documents import Document

from lectoria.infrastructure.knowledge_loader import load_knowledge
from scripts import search_knowledge


class FakeSearchStore:
    def __init__(self, documents: list[tuple[Document, float]]) -> None:
        self.documents = documents

    def search(
        self, query: str, *, limit: int, filters: dict | None = None
    ) -> list[tuple[Document, float]]:
        return self.documents


def test_cli_keeps_command_and_emits_clean_json(monkeypatch, capsys) -> None:
    knowledge = Path(__file__).resolve().parents[1] / "data" / "knowledge"
    documents = load_knowledge(
        knowledge / "knowledge_chunks.jsonl", knowledge / "sources.json"
    ).documents
    selected = {doc.id: doc for doc in documents}
    store = FakeSearchStore(
        [(selected["FRONTIERS2017-03"], 0.05), (selected["IES2016-04"], 0.30)]
    )
    monkeypatch.setattr(
        search_knowledge, "get_settings", lambda: SimpleNamespace(rag_top_k=5)
    )
    monkeypatch.setattr(search_knowledge, "build_knowledge_store", lambda _: store)
    command = [
        "fluidez en lectura oral",
        "--skill",
        "fluidez",
        "--modality",
        "audio",
        "--limit",
        "3",
    ]
    assert search_knowledge.main(command) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert captured.err == ""
    assert [item["id"] for item in payload] == ["IES2016-04", "FRONTIERS2017-03"]
    assert "filter_skill_" not in captured.out
    assert "filter_modality_" not in captured.out
    assert "content_hash" not in captured.out
    assert search_knowledge.main([*command, "--pretty"]) == 0
    pretty = capsys.readouterr().out
    assert "\n  {" in pretty
    assert json.loads(pretty) == payload


def test_cli_errors_go_to_stderr_without_provider_details(monkeypatch, capsys) -> None:
    class FailingStore:
        def search(self, query: str, *, limit: int, filters: dict | None = None):
            raise ValueError("secret provider detail")

    monkeypatch.setattr(
        search_knowledge, "get_settings", lambda: SimpleNamespace(rag_top_k=5)
    )
    monkeypatch.setattr(
        search_knowledge, "build_knowledge_store", lambda _: FailingStore()
    )
    assert search_knowledge.main(["lectura oral"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == "Search failed: validation_error"
