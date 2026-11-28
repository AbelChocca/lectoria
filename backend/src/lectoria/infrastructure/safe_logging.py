"""Structured P3 failures without provider messages or student data."""

import json
import logging
import traceback
from pathlib import Path
from typing import Literal
from uuid import UUID

Stage = Literal["agent", "gemini", "rag", "tool", "pdf"]
_LOGGER = logging.getLogger("uvicorn.error")
_SAFE_CODES = {
    "authentication_error",
    "database_connection_error",
    "external_operation_error",
    "incomplete_generation",
    "invalid_plan",
    "pdf_error",
    "quota_error",
    "references_required",
    "reservation_lost",
    "timeout",
    "validation_error",
}


def log_p3_failure(
    stage: Stage,
    exc: BaseException,
    *,
    assessment_id: UUID,
    code: str | None = None,
) -> None:
    """Log exception types and stack locations, never exception messages or locals."""
    chain = []
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen and len(chain) < 6:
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
        current = current.__cause__ or current.__context__
    event = {
        "event": "worksheet_generation_failed",
        "assessment_id": str(assessment_id),
        "stage": stage,
        "exception_type": type(exc).__name__,
        "code": code if code in _SAFE_CODES else None,
        "traceback": chain,
    }
    _LOGGER.error(json.dumps(event, ensure_ascii=False, separators=(",", ":")))
