"""Validate the curated corpus and optionally upsert it into pgvector."""

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from lectoria.infrastructure.config import get_settings
from lectoria.infrastructure.knowledge_errors import error_category
from lectoria.infrastructure.knowledge_loader import LoadReport, load_knowledge
from lectoria.infrastructure.knowledge_store import (
    KnowledgeStore,
    build_knowledge_store,
)

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "data" / "knowledge"


@dataclass(frozen=True)
class IngestStats:
    valid: int
    invalid: int
    updated: int = 0
    skipped: int = 0


def ingest_report(
    report: LoadReport,
    *,
    dry_run: bool,
    batch_size: int,
    store_factory: Callable[[], KnowledgeStore] = lambda: build_knowledge_store(
        get_settings()
    ),
) -> IngestStats:
    if batch_size < 1:
        raise ValueError("batch size must be positive")
    if report.issues:
        raise ValueError("corpus contains invalid records")
    if dry_run:
        return IngestStats(valid=len(report.documents), invalid=0)
    store = store_factory()
    updated = skipped = 0
    for start in range(0, len(report.documents), batch_size):
        changed, unchanged = store.upsert_batch(
            report.documents[start : start + batch_size]
        )
        updated += changed
        skipped += unchanged
    return IngestStats(
        valid=len(report.documents), invalid=0, updated=updated, skipped=skipped
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--batch-size", type=int, default=None)
    args = parser.parse_args(argv)

    try:
        report = load_knowledge(
            KNOWLEDGE_DIR / "knowledge_chunks.jsonl", KNOWLEDGE_DIR / "sources.json"
        )
        print(f"Valid documents: {len(report.documents)}")
        print(f"Invalid documents: {len(report.issues)}")
        print("Valid IDs: " + ", ".join(str(doc.id) for doc in report.documents))
        for issue in report.issues:
            print(f"Invalid line {issue.line}: {issue.reason}")
        default_batch_size = 5 if args.dry_run else get_settings().rag_ingest_batch_size
        batch_size = (
            args.batch_size if args.batch_size is not None else default_batch_size
        )
        stats = ingest_report(report, dry_run=args.dry_run, batch_size=batch_size)
        mode = "dry-run" if args.dry_run else "ingestion"
        print(
            f"{mode} complete: valid={stats.valid} invalid={stats.invalid} "
            f"updated={stats.updated} skipped={stats.skipped}"
        )
        return 0
    except Exception as exc:
        print(f"Ingestion failed: {error_category(exc)}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
