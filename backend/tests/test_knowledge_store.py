from copy import deepcopy

import pytest
from langchain_core.documents import Document
from langchain_postgres.vectorstores import DistanceStrategy
from pydantic import SecretStr

from lectoria.infrastructure import knowledge_store as knowledge_store_module
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.knowledge_store import (
    DimensionCheckedEmbeddings,
    KnowledgeStore,
    build_knowledge_store,
)


class FakePGVector:
    def __init__(self) -> None:
        self.saved: dict[str, Document] = {}
        self.calls = 0

    def get_by_ids(self, ids: list[str]) -> list[Document]:
        return [deepcopy(self.saved[id]) for id in ids if id in self.saved]

    def add_documents(self, documents: list[Document], *, ids: list[str]) -> list[str]:
        self.calls += 1
        for document, id in zip(documents, ids, strict=True):
            self.saved[id] = deepcopy(document)
        return ids

    def similarity_search_with_score(
        self, query: str, *, k: int, filter: dict | None
    ) -> list[tuple[Document, float]]:
        self.last_search = (query, k, filter)
        return [(document, 0.25) for document in self.saved.values()]


def test_idempotent_upsert_and_changed_document() -> None:
    fake = FakePGVector()
    store = KnowledgeStore(fake, "gemini-embedding-001", 1536)
    first = Document(id="S1-01", page_content="Texto 1", metadata={"source_id": "S1"})
    second = Document(id="S1-02", page_content="Texto 2", metadata={"source_id": "S1"})
    assert store.upsert_batch([first, second]) == (2, 0)
    assert store.upsert_batch([first, second]) == (0, 2)
    assert fake.calls == 1
    changed = Document(
        id="S1-01", page_content="Texto actualizado", metadata={"source_id": "S1"}
    )
    assert store.upsert_batch([changed, second]) == (1, 1)
    assert fake.calls == 2
    assert fake.saved["S1-01"].page_content == "Texto actualizado"


def test_store_forwards_cosine_distance_and_filters() -> None:
    fake = FakePGVector()
    fake.saved["S1-01"] = Document(id="S1-01", page_content="texto")
    store = KnowledgeStore(fake, "gemini-embedding-001", 1536)
    assert store.search("lectura", limit=4, filters={"filter_skill_test": True}) == [
        (fake.saved["S1-01"], 0.25)
    ]
    assert fake.last_search == ("lectura", 4, {"filter_skill_test": True})


def test_dimension_check_rejects_provider_mismatch() -> None:
    class FakeEmbeddings:
        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [[0.1, 0.2] for _ in texts]

        def embed_query(self, text: str) -> list[float]:
            return [0.1, 0.2]

    embeddings = DimensionCheckedEmbeddings(FakeEmbeddings(), 1536)
    with pytest.raises(ValueError, match="dimension"):
        embeddings.embed_documents(["texto"])
    with pytest.raises(ValueError, match="dimension"):
        embeddings.embed_query("consulta")


def test_live_store_requires_key_without_exposing_it() -> None:
    settings = Settings(_env_file=None, google_api_key=None)
    with pytest.raises(ValueError, match="GOOGLE_API_KEY is required"):
        build_knowledge_store(settings)


def test_database_url_accepts_existing_name(monkeypatch) -> None:
    monkeypatch.delenv("PASITO_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/test")
    settings = Settings(_env_file=None)
    assert settings.database_url == "postgresql+psycopg://localhost/test"


def test_live_adapter_uses_key_and_dimensions_only_when_built(monkeypatch) -> None:
    captured: dict[str, dict] = {}

    def fake_embedding_client(**kwargs):
        captured["embedding"] = kwargs
        return object()

    def fake_pgvector(**kwargs):
        captured["vector_store"] = kwargs
        return FakePGVector()

    monkeypatch.setattr(
        knowledge_store_module, "GoogleGenerativeAIEmbeddings", fake_embedding_client
    )
    monkeypatch.setattr(knowledge_store_module, "PGVector", fake_pgvector)
    settings = Settings(
        _env_file=None,
        google_api_key=SecretStr("fake-test-key"),
        google_embedding_dimensions=1536,
    )
    assert "fake-test-key" not in repr(settings)
    adapter = build_knowledge_store(settings)
    assert isinstance(adapter, KnowledgeStore)
    assert captured["embedding"]["model"] == "gemini-embedding-001"
    assert captured["embedding"]["google_api_key"] == "fake-test-key"
    assert captured["embedding"]["vertexai"] is False
    assert captured["embedding"]["output_dimensionality"] == 1536
    assert captured["vector_store"]["embedding_length"] == 1536
    assert captured["vector_store"]["pre_delete_collection"] is False
    assert captured["vector_store"]["distance_strategy"] == DistanceStrategy.COSINE
