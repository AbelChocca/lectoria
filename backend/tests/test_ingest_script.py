from google.genai.errors import ClientError
from langchain_core.documents import Document
from psycopg import OperationalError as PsycopgOperationalError

from lectoria.infrastructure.knowledge_errors import error_category
from lectoria.infrastructure.knowledge_loader import LoadReport
from scripts.ingest_knowledge import ingest_report, main


def test_dry_run_does_not_create_external_clients(capsys) -> None:
    report = LoadReport(documents=[Document(id="S1-01", page_content="Texto")])

    def forbidden_store():
        raise AssertionError("external client must not be initialized")

    stats = ingest_report(
        report, dry_run=True, batch_size=2, store_factory=forbidden_store
    )
    assert stats.valid == 1
    assert stats.updated == 0
    assert main(["--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "Valid documents: 25" in output
    assert "Invalid documents: 0" in output
    assert main(["--dry-run", "--batch-size", "0"]) == 1


def test_authentication_and_quota_errors_are_safe() -> None:
    secret = "never-print-this-token"
    authentication = ClientError(401, {"error": {"message": secret}})
    quota = ClientError(429, {"error": {"message": secret}})
    assert error_category(authentication) == "authentication_error"
    assert error_category(quota) == "quota_error"
    assert error_category(PsycopgOperationalError("connection refused")) == (
        "database_connection_error"
    )
    assert secret not in error_category(authentication)
    try:
        raise RuntimeError("provider wrapper") from quota
    except RuntimeError as wrapped:
        assert error_category(wrapped) == "quota_error"
