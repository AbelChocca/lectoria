"""Run a scientific evidence search against the ingested collection."""

import argparse
import json
import sys

from lectoria.application.scientific_retriever import ScientificKnowledgeRetriever
from lectoria.infrastructure.config import get_settings
from lectoria.infrastructure.knowledge_errors import error_category
from lectoria.infrastructure.knowledge_store import build_knowledge_store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--skill")
    parser.add_argument("--modality")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    try:
        settings = get_settings()
        retriever = ScientificKnowledgeRetriever(
            build_knowledge_store(settings), default_top_k=settings.rag_top_k
        )
        results = retriever.search(
            args.query, skill=args.skill, modality=args.modality, limit=args.limit
        )
        print(
            json.dumps(
                [item.model_dump(mode="json") for item in results],
                ensure_ascii=False,
                indent=2 if args.pretty else None,
            )
        )
        return 0
    except Exception as exc:
        print(f"Search failed: {error_category(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
