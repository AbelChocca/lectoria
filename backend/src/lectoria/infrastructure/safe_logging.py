"""Structured P3 failures without provider messages or student data."""

import json
import logging
import traceback
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import ValidationError

Stage = Literal["agent", "gemini", "rag", "tool", "pdf"]
ToolName = Literal["match_literacy_patterns", "create_worksheet"]
ToolOutcome = Literal[
    "success", "empty", "insufficient", "cached", "duplicate", "extra", "error"
]
_LOGGER = logging.getLogger("uvicorn.error")
_SAFE_CODES = {
    "authentication_error",
    "clinical_claim",
    "database_connection_error",
    "duplicate_generation",
    "duplicate_search",
    "embedding_provider_error",
    "external_operation_error",
    "generation_in_progress",
    "incomplete_generation",
    "invalid_plan",
    "invalid_references",
    "no_findings",
    "not_confirmed",
    "pdf_error",
    "quota_error",
    "references_required",
    "reservation_lost",
    "search_limit",
    "timeout",
    "validation_error",
}


_SAFE_CLINICAL_REASONS = {
    "diagnostic_claim",
    "clinical_probability",
    "therapeutic_promise",
}


def validation_error_details(
    exc: ValidationError, *, limit: int = 20
) -> tuple[int, list[dict[str, str]]]:
    """Return total error count and safe (loc, type) pairs without input or ctx."""
    errors = exc.errors(include_url=False, include_context=False, include_input=False)
    details = [
        {
            "loc": ".".join(str(part) for part in err.get("loc", ())) or "__root__",
            "type": str(err.get("type", "unknown")),
        }
        for err in errors[:limit]
    ]
    return len(errors), details


def log_p3_failure(
    stage: Stage,
    exc: BaseException,
    *,
    assessment_id: UUID,
    code: str | None = None,
    reason: str | None = None,
    error_count: int | None = None,
    validation_errors: list[dict[str, str]] | None = None,
) -> None:
    """Log exception types and stack locations, never exception messages or locals."""
    chain = []
    pending: list[BaseException] = [exc]
    seen: set[int] = set()
    while pending and len(chain) < 8:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        chain.append(
            {
                "exception_type": type(current).__name__,
                "frames": [
                    {
                        "file": Path(frame.filename).name,
                        "line": frame.lineno,
                        "function": frame.name,
                    }
                    for frame in traceback.extract_tb(current.__traceback__, limit=16)
                ],
            }
        )
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        if current.__context__ is not None:
            pending.append(current.__context__)
        if current.__cause__ is not None:
            pending.append(current.__cause__)
    event: dict[str, object] = {
        "event": "worksheet_generation_failed",
        "assessment_id": str(assessment_id),
        "stage": stage,
        "exception_type": type(exc).__name__,
        "code": code if code in _SAFE_CODES else None,
        "traceback": chain,
    }
    if reason in _SAFE_CLINICAL_REASONS:
        event["reason"] = reason
    if error_count is not None:
        event["error_count"] = error_count
    if validation_errors is not None:
        event["validation_errors"] = validation_errors
    _LOGGER.error(json.dumps(event, ensure_ascii=False, separators=(",", ":")))


def log_p3_tool_result(
    tool: ToolName,
    outcome: ToolOutcome,
    *,
    assessment_id: UUID,
    result_count: int | None = None,
    direct_count: int | None = None,
    code: str | None = None,
    strategy: Literal["strict", "normalized", "fallback"] | None = None,
) -> None:
    """Record only tool status and counts; never arguments or returned documents."""
    event = {
        "event": "worksheet_tool_result",
        "assessment_id": str(assessment_id),
        "tool": tool,
        "outcome": outcome,
        "result_count": result_count,
        "direct_count": direct_count,
        "code": code if code in _SAFE_CODES else None,
        "strategy": strategy,
    }
    _LOGGER.info(json.dumps(event, ensure_ascii=False, separators=(",", ":")))
