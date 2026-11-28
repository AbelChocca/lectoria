"""Safe error categories for CLI operations; never include provider payloads."""

import psycopg
from google.genai.errors import ClientError
from httpx import TimeoutException
from sqlalchemy.exc import OperationalError


def error_category(exc: Exception) -> str:
    pending: list[BaseException] = [exc]
    seen: set[int] = set()
    saw_value_error = False
    while pending and len(seen) < 16:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, ClientError):
            if current.code in {401, 403}:
                return "authentication_error"
            if current.code == 429:
                return "quota_error"
            return "embedding_provider_error"
        if isinstance(current, (OperationalError, psycopg.OperationalError)):
            return "database_connection_error"
        if isinstance(current, (TimeoutError, TimeoutException)):
            return "timeout"
        saw_value_error |= isinstance(current, ValueError)
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        if current.__context__ is not None:
            pending.append(current.__context__)
        if current.__cause__ is not None:
            pending.append(current.__cause__)
    if saw_value_error:
        return "validation_error"
    return "external_operation_error"
