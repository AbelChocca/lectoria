"""Small, deterministic reranking of filtered scientific evidence."""

import math
import re
import unicodedata
from typing import Any, Literal, Protocol

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, Field

from lectoria.infrastructure.knowledge_loader import filter_key

_STOPWORDS = {"a", "de", "del", "el", "en", "la", "las", "los", "para", "por", "y"}


def _terms(value: str) -> set[str]:
    plain = "".join(
        character
        for character in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(character)
    )
    return {word for word in re.findall(r"\b\w+\b", plain) if word not in _STOPWORDS}


def _field_terms(value: str | list[str] | None) -> set[str]:
    if isinstance(value, str):
        return _terms(value)
    return _terms(" ".join(value or []))


class SearchStore(Protocol):
    def search(
        self, query: str, *, limit: int, filters: dict | None = None
    ) -> list[tuple[Document, float]]: ...


class ScientificEvidence(BaseModel):
    """Public evidence; storage keys and vector distances are intentionally absent."""

    model_config = ConfigDict(extra="forbid")

    id: str
    content: str
    source_id: str
    source_url: str | None = None
    title: str | None = None
    topic: str | None = None
    skills: list[str] = Field(default_factory=list)
    modalities: list[str] = Field(default_factory=list)
    observable_patterns: list[str] = Field(default_factory=list)
    pedagogical_applications: list[str] = Field(default_factory=list)
    bibliography: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    evidence_basis: str | None = None
    evidence_strength: str | None = None
    access_scope: str | None = None
    clinical_use: str | None = None
    relevance: Literal["direct", "indirect"]
    relevance_basis: Literal[
        "topic_or_observation", "content_or_skill", "semantic_only"
    ]


class ScientificKnowledgeRetriever:
    def __init__(self, store: SearchStore, *, default_top_k: int = 5) -> None:
        if not 1 <= default_top_k <= 50:
            raise ValueError("default_top_k must be between 1 and 50")
        self.store = store
        self.default_top_k = default_top_k

    def search(
        self,
        query: str,
        *,
        skill: str | None = None,
        modality: str | None = None,
        limit: int | None = None,
    ) -> list[ScientificEvidence]:
        query_terms = _terms(query)
        if not query_terms:
            raise ValueError("query must contain searchable terms")
        top_k = limit if limit is not None else self.default_top_k
        if not 1 <= top_k <= 50:
            raise ValueError("limit must be between 1 and 50")

        filters: dict[str, bool] = {}
        if skill is not None:
            filters[filter_key("skill", skill)] = True
        if modality is not None:
            filters[filter_key("modality", modality)] = True
        context_terms = query_terms - _terms(skill or "") - _terms(modality or "")
        if not context_terms:
            context_terms = query_terms

        # Three times the requested limit gives the topical check room to select.
        # The floor covers short queries; the cap bounds work on a larger corpus.
        fetch_k = min(max(top_k * 3, 12), 100)
        candidates = self.store.search(query, limit=fetch_k, filters=filters or None)
        ranked: list[tuple[int, float, str, Document, str]] = []
        for document, cosine_distance in candidates:
            if any(document.metadata.get(key) is not True for key in filters):
                continue
            if not math.isfinite(cosine_distance):
                raise ValueError("vector store returned a non-finite distance")
            metadata = document.metadata
            topical = _field_terms(metadata.get("topic")) | _field_terms(
                metadata.get("observable_patterns")
            )
            supporting = (
                _field_terms(metadata.get("skills"))
                | _field_terms(metadata.get("content"))
                | _field_terms(metadata.get("pedagogical_applications"))
            )
            topical_match = bool(context_terms & topical)
            if topical_match and metadata.get("evidence_basis") == "source_summary":
                tier, basis = 0, "topic_or_observation"
            elif topical_match:
                tier, basis = 1, "topic_or_observation"
            elif context_terms & supporting:
                tier, basis = 2, "content_or_skill"
            elif cosine_distance < 1.0:  # Positive cosine similarity.
                tier, basis = 3, "semantic_only"
            else:
                continue
            ranked.append((tier, cosine_distance, str(document.id), document, basis))

        ranked.sort(key=lambda candidate: candidate[:3])
        return [
            self._public_result(document, tier, basis)
            for tier, _, _, document, basis in ranked[:top_k]
        ]

    @staticmethod
    def _public_result(document: Document, tier: int, basis: str) -> ScientificEvidence:
        metadata = document.metadata
        bibliography = metadata.get("bibliography") or {}
        return ScientificEvidence(
            id=str(document.id or metadata["id"]),
            content=metadata.get("content") or document.page_content,
            source_id=metadata["source_id"],
            source_url=metadata.get("source_url") or bibliography.get("url"),
            title=metadata.get("title"),
            topic=metadata.get("topic"),
            skills=metadata.get("skills") or [],
            modalities=metadata.get("modalities") or [],
            observable_patterns=metadata.get("observable_patterns") or [],
            pedagogical_applications=metadata.get("pedagogical_applications") or [],
            bibliography=bibliography,
            limitations=metadata.get("limitations") or [],
            evidence_basis=metadata.get("evidence_basis"),
            evidence_strength=metadata.get("evidence_strength"),
            access_scope=metadata.get("access_scope"),
            clinical_use=metadata.get("clinical_use"),
            relevance="direct" if tier == 0 else "indirect",
            relevance_basis=basis,
        )
