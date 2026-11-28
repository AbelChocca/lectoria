"""Read the curated scientific corpus without changing its content."""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class KnowledgeChunk(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    embedding_text: str | None = None
    title: str | None = None
    source_url: str | None = None
    section: str | None = None
    topic: str | None = None
    skills: list[str] = Field(default_factory=list)
    modalities: list[str] = Field(default_factory=list)
    observable_patterns: list[str] = Field(default_factory=list)
    pedagogical_applications: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    evidence_basis: str | None = None
    evidence_strength: str | None = None
    clinical_use: str | None = None

    @field_validator("id", "source_id", "content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("required text must not be blank")
        return value

    @field_validator("skills", mode="before")
    @classmethod
    def normalize_skills(cls, value: Any) -> Any:
        return [value] if isinstance(value, str) else value


@dataclass(frozen=True)
class LoadIssue:
    line: int
    reason: str


@dataclass
class LoadReport:
    documents: list[Document] = field(default_factory=list)
    issues: list[LoadIssue] = field(default_factory=list)


def filter_key(kind: str, value: str) -> str:
    """Create an exact JSONB boolean field for a list member."""
    normalized = value.strip().casefold()
    if not normalized:
        raise ValueError("filter value must not be blank")
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return f"filter_{kind}_{digest}"


def chunk_to_document(chunk: KnowledgeChunk, source: dict[str, Any]) -> Document:
    # The source text is the fallback when a future chunk lacks embedding_text.
    embedding_text = chunk.embedding_text or chunk.content
    if not embedding_text.strip():
        raise ValueError("empty_indexable_content")
    metadata = chunk.model_dump(mode="json", exclude={"embedding_text"})
    metadata["bibliography"] = source
    metadata["embedding_text_origin"] = (
        "embedding_text" if chunk.embedding_text else "content"
    )
    for kind, values in (("skill", chunk.skills), ("modality", chunk.modalities)):
        for value in values:
            metadata[filter_key(kind, value)] = True
    return Document(id=chunk.id, page_content=embedding_text, metadata=metadata)


def load_knowledge(chunks_path: Path, sources_path: Path) -> LoadReport:
    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    if not isinstance(sources, dict):
        raise ValueError("sources catalog must be an object")

    report = LoadReport()
    seen: set[str] = set()
    with chunks_path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                report.issues.append(LoadIssue(line_number, "empty_line"))
                continue
            try:
                chunk = KnowledgeChunk.model_validate_json(line)
                if chunk.id in seen:
                    raise ValueError("duplicate_id")
                seen.add(chunk.id)
                source = sources.get(chunk.source_id)
                if not isinstance(source, dict):
                    raise ValueError("unknown_source")
                report.documents.append(chunk_to_document(chunk, source))
            except ValidationError:
                report.issues.append(LoadIssue(line_number, "invalid_schema"))
            except (ValueError, json.JSONDecodeError) as exc:
                report.issues.append(LoadIssue(line_number, str(exc)))
    return report
