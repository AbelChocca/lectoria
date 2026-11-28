from pathlib import Path

import pytest
from langchain_core.documents import Document

from lectoria.application.scientific_retriever import ScientificKnowledgeRetriever
from lectoria.infrastructure.knowledge_loader import filter_key, load_knowledge


class FakeSearchStore:
    def __init__(self, results: list[tuple[Document, float]]) -> None:
        self.results = results
        self.filters: dict | None = None
        self.limit: int | None = None

    def search(
        self, query: str, *, limit: int, filters: dict | None = None
    ) -> list[tuple[Document, float]]:
        self.filters = filters
        self.limit = limit
        return self.results[:limit]


@pytest.fixture
def example_documents() -> tuple[Document, Document]:
    knowledge = Path(__file__).resolve().parents[1] / "data" / "knowledge"
    report = load_knowledge(
        knowledge / "knowledge_chunks.jsonl", knowledge / "sources.json"
    )
    by_id = {document.id: document for document in report.documents}
    return by_id["IES2016-04"], by_id["FRONTIERS2017-03"]


def test_direct_evidence_beats_closer_indirect_and_preserves_sources(
    example_documents: tuple[Document, Document],
) -> None:
    ies, frontiers = example_documents
    store = FakeSearchStore([(frontiers, 0.05), (ies, 0.30)])
    results = ScientificKnowledgeRetriever(store).search(
        "fluidez en lectura oral", skill="fluidez", modality="audio", limit=3
    )
    assert store.limit == 12
    assert store.filters == {
        filter_key("skill", "fluidez"): True,
        filter_key("modality", "audio"): True,
    }
    assert [item.id for item in results] == ["IES2016-04", "FRONTIERS2017-03"]
    assert results[0].relevance == "direct"
    assert results[0].relevance_basis == "topic_or_observation"
    assert results[0].evidence_basis == "source_summary"
    assert results[0].evidence_strength == "moderate"
    assert results[0].access_scope == "landing_page_recommendations_only"
    assert results[1].relevance == "indirect"
    assert results[1].relevance_basis == "content_or_skill"
    assert results[1].evidence_basis == "pedagogical_extrapolation"
    assert results[1].evidence_strength is None
    assert results[1].access_scope == "full_article"
    for result in results:
        assert result.bibliography["url"] == result.source_url
        assert result.limitations
        assert result.pedagogical_applications
        assert result.clinical_use
        public = result.model_dump(mode="json")
        assert public["content"] == result.content
        assert "metadata" not in public
        assert "text" not in public
        assert "embedding_text" not in public
        assert "similarity_score" not in public
        assert not any(key.startswith("filter_") for key in public)


def test_strict_filters_drop_unmarked_candidates(
    example_documents: tuple[Document, Document],
) -> None:
    ies, _ = example_documents
    unmarked = ies.model_copy(deep=True)
    unmarked.id = "UNMARKED"
    del unmarked.metadata[filter_key("modality", "audio")]
    store = FakeSearchStore([(unmarked, 0.01), (ies, 0.20)])
    results = ScientificKnowledgeRetriever(store).search(
        "fluidez en lectura oral", skill="fluidez", modality="audio", limit=3
    )
    assert [item.id for item in results] == ["IES2016-04"]


def test_semantic_only_is_indirect_and_nonpositive_candidates_are_removed(
    example_documents: tuple[Document, Document],
) -> None:
    _, frontiers = example_documents
    store = FakeSearchStore([(frontiers, 0.70)])
    results = ScientificKnowledgeRetriever(store).search("prosodia expresiva", limit=3)
    assert len(results) == 1
    assert results[0].relevance == "indirect"
    assert results[0].relevance_basis == "semantic_only"
    store.results = [(frontiers, 1.20)]
    assert (
        ScientificKnowledgeRetriever(store).search("prosodia expresiva", limit=3) == []
    )


def test_cosine_distance_orders_within_same_relevance_group(
    example_documents: tuple[Document, Document],
) -> None:
    ies, _ = example_documents
    farther = ies.model_copy(deep=True)
    farther.id = "FARTHER"
    store = FakeSearchStore([(farther, 0.40), (ies, 0.10)])
    results = ScientificKnowledgeRetriever(store).search("lectura oral", limit=2)
    assert [item.id for item in results] == ["IES2016-04", "FARTHER"]


def test_topical_extrapolation_stays_indirect(
    example_documents: tuple[Document, Document],
) -> None:
    ies, frontiers = example_documents
    extrapolation = frontiers.model_copy(deep=True)
    extrapolation.metadata["topic"] = "Lectura oral"
    store = FakeSearchStore([(extrapolation, 0.01), (ies, 0.30)])
    results = ScientificKnowledgeRetriever(store).search("lectura oral", limit=2)
    assert [item.id for item in results] == ["IES2016-04", "FRONTIERS2017-03"]
    assert results[1].relevance == "indirect"
    assert results[1].relevance_basis == "topic_or_observation"
    assert results[1].evidence_basis == "pedagogical_extrapolation"


def test_bad_query_limit_and_score(
    example_documents: tuple[Document, Document],
) -> None:
    ies, _ = example_documents
    retriever = ScientificKnowledgeRetriever(FakeSearchStore([(ies, float("nan"))]))
    with pytest.raises(ValueError, match="query"):
        retriever.search(" ")
    with pytest.raises(ValueError, match="limit"):
        retriever.search("lectura", limit=51)
    with pytest.raises(ValueError, match="limit"):
        retriever.search("lectura", limit=0)
    with pytest.raises(ValueError, match="non-finite"):
        retriever.search("lectura")
