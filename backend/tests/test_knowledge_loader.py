import json
from pathlib import Path

from lectoria.infrastructure.knowledge_loader import filter_key, load_knowledge

KNOWLEDGE = Path(__file__).resolve().parents[1] / "data" / "knowledge"


def test_real_corpus_parses_and_preserves_provenance() -> None:
    report = load_knowledge(
        KNOWLEDGE / "knowledge_chunks.jsonl", KNOWLEDGE / "sources.json"
    )
    assert len(report.documents) == 25
    assert not report.issues
    assert len({doc.metadata["source_id"] for doc in report.documents}) == 6
    first = report.documents[0]
    assert first.id == "PLOS2020-01"
    assert first.page_content
    assert first.metadata["content"]
    assert first.metadata["source_url"]
    assert first.metadata["bibliography"]["url"]
    assert first.metadata["limitations"]
    assert first.metadata["clinical_use"]
    assert first.metadata["skills"] == ["cribado"]
    assert first.metadata[filter_key("skill", "cribado")] is True
    assert first.metadata[filter_key("modality", "audio")] is True


def test_invalid_and_duplicate_chunks_are_reported(tmp_path: Path) -> None:
    sources = tmp_path / "sources.json"
    sources.write_text(json.dumps({"S1": {"url": "https://example.org/source"}}))
    chunks = tmp_path / "chunks.jsonl"
    rows = [
        {"id": "S1-01", "source_id": "S1", "content": "Texto original"},
        {"id": "S1-01", "source_id": "S1", "content": "Otro texto"},
        {"id": "S1-02", "source_id": "S1", "content": "   "},
        {"id": "S2-01", "source_id": "S2", "content": "Sin catálogo"},
    ]
    chunks.write_text("\n".join(json.dumps(row) for row in rows) + "\n{broken\n")
    report = load_knowledge(chunks, sources)
    assert len(report.documents) == 1
    assert report.documents[0].page_content == "Texto original"
    assert report.documents[0].metadata["embedding_text_origin"] == "content"
    assert [issue.reason for issue in report.issues] == [
        "duplicate_id",
        "invalid_schema",
        "unknown_source",
        "invalid_schema",
    ]


def test_empty_embedding_text_uses_original_content(tmp_path: Path) -> None:
    sources = tmp_path / "sources.json"
    sources.write_text(json.dumps({"S1": {"title": "Fuente"}}))
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        json.dumps(
            {
                "id": "S1-01",
                "source_id": "S1",
                "content": "Texto indexable",
                "embedding_text": "",
                "limitations": ["Alcance limitado"],
            }
        )
    )
    report = load_knowledge(chunks, sources)
    assert report.documents[0].page_content == "Texto indexable"
    assert report.documents[0].metadata["limitations"] == ["Alcance limitado"]
