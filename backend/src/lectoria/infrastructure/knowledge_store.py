"""Lazy Gemini embedding and PostgreSQL vector store adapters."""

import hashlib
import json
from collections.abc import Sequence

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_postgres import PGVector
from langchain_postgres.vectorstores import DistanceStrategy

from lectoria.infrastructure.config import Settings


class DimensionCheckedEmbeddings(Embeddings):
    def __init__(self, client: GoogleGenerativeAIEmbeddings, dimensions: int) -> None:
        self.client = client
        self.dimensions = dimensions

    def _check(self, vector: list[float]) -> list[float]:
        if len(vector) != self.dimensions:
            raise ValueError(
                "embedding dimension does not match configured pgvector size"
            )
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._check(vector) for vector in self.client.embed_documents(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self._check(self.client.embed_query(text))


def build_knowledge_store(settings: Settings) -> "KnowledgeStore":
    if (
        settings.google_api_key is None
        or not settings.google_api_key.get_secret_value()
    ):
        raise ValueError("GOOGLE_API_KEY is required for live vector operations")
    client = GoogleGenerativeAIEmbeddings(
        model=settings.google_embedding_model,
        google_api_key=settings.google_api_key.get_secret_value(),
        vertexai=False,
        output_dimensionality=settings.google_embedding_dimensions,
    )
    embeddings = DimensionCheckedEmbeddings(
        client, settings.google_embedding_dimensions
    )
    store = PGVector(
        embeddings=embeddings,
        connection=settings.database_url,
        collection_name=settings.vector_collection_name,
        embedding_length=settings.google_embedding_dimensions,
        collection_metadata={
            "embedding_model": settings.google_embedding_model,
            "embedding_dimensions": settings.google_embedding_dimensions,
        },
        use_jsonb=True,
        pre_delete_collection=False,
        distance_strategy=DistanceStrategy.COSINE,
    )
    return KnowledgeStore(
        store, settings.google_embedding_model, settings.google_embedding_dimensions
    )


def document_hash(document: Document, model: str, dimensions: int) -> str:
    payload = {
        "page_content": document.page_content,
        "metadata": {k: v for k, v in document.metadata.items() if k != "content_hash"},
        "embedding_model": model,
        "embedding_dimensions": dimensions,
    }
    encoded = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class KnowledgeStore:
    def __init__(self, store: PGVector, model: str, dimensions: int) -> None:
        self.store = store
        self.model = model
        self.dimensions = dimensions

    def upsert_batch(self, documents: Sequence[Document]) -> tuple[int, int]:
        if not documents:
            return 0, 0
        if any(document.id is None for document in documents):
            raise ValueError("every knowledge document requires a stable id")
        ids = [str(document.id) for document in documents]
        existing = {str(doc.id): doc for doc in self.store.get_by_ids(ids)}
        changed: list[Document] = []
        for document in documents:
            digest = document_hash(document, self.model, self.dimensions)
            current = existing.get(str(document.id))
            if current and current.metadata.get("content_hash") == digest:
                continue
            updated = document.model_copy(deep=True)
            updated.metadata["content_hash"] = digest
            updated.metadata["embedding_model"] = self.model
            updated.metadata["embedding_dimensions"] = self.dimensions
            changed.append(updated)
        if changed:
            self.store.add_documents(changed, ids=[str(doc.id) for doc in changed])
        return len(changed), len(documents) - len(changed)

    def search(
        self, query: str, *, limit: int, filters: dict | None = None
    ) -> list[tuple[Document, float]]:
        """Return documents with raw cosine distance (lower is closer)."""
        return self.store.similarity_search_with_score(query, k=limit, filter=filters)
