"""Safe error categories for CLI operations; never include provider payloads."""

import psycopg
from google.genai.errors import ClientError
from httpx import TimeoutException
from sqlalchemy.exc import OperationalError


def error_category(exc: Exception) -> str:
    current: BaseException | None = exc
    for _ in range(6):
        if current is None:
            break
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
        current = current.__cause__ or current.__context__
    if isinstance(exc, ValueError):
        return "validation_error"
    return "external_operation_error"
