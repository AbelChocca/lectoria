from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.exc import SQLAlchemyError

from lectoria.api.assessments import (
    get_analyze_evidence,
    get_repository,
    get_worksheet_repository,
)
from lectoria.application.analyze_evidence import AnalyzeEvidence
from lectoria.domain.schemas import (
    EvidenceKind,
    ExtractedContent,
    ObservationDraft,
    WorksheetRead,
)
from lectoria.infrastructure.config import Settings
from lectoria.infrastructure.evidence_storage import LocalEvidenceStorage
from lectoria.infrastructure.gemini_evidence import GeminiProcessingError
from lectoria.main import create_app


class FakeRepository:
    def __init__(self) -> None:
        self.assessment = None

    def student_exists(self, student_id):
        return True

    def save(self, assessment, inputs, storage_paths, teacher_context):
        self.assessment = assessment

    def get(self, assessment_id):
        if self.assessment and self.assessment.id == assessment_id:
            return self.assessment
        return None


class FakeAnalyzer:
    def __init__(self) -> None:
        self.calls = 0

    def analyze(self, evidence, *, teacher_context, task_instructions):
        self.calls += 1
        if evidence.kind == EvidenceKind.TEXT:
            return ExtractedContent(
                response_text=evidence.text,
                extraction_confidence="clear",
                observations=[
                    ObservationDraft(
                        category="lectura",
                        observation="Se observa la palabra sol",
                        supporting_excerpt="sol",
                    )
                ],
            )
        return ExtractedContent(
            extraction_confidence="uncertain",
            warnings=["No hay respuesta lingüística identificable"],
        )


@pytest.fixture
def client_bundle(tmp_path: Path):
    settings = Settings(_env_file=None, env="test", evidence_dir=tmp_path)
    app = create_app(settings)
    repository = FakeRepository()
    analyzer = FakeAnalyzer()
    use_case = AnalyzeEvidence(analyzer, repository, LocalEvidenceStorage(tmp_path))
    app.dependency_overrides[get_analyze_evidence] = lambda: use_case
    app.dependency_overrides[get_repository] = lambda: repository
    with TestClient(app) as client:
        yield client, repository, analyzer


def test_text_assessment_and_get(client_bundle) -> None:
    client, repository, analyzer = client_bundle
    response = client.post(
        "/api/v1/assessments",
        data={
            "student_id": str(uuid4()),
            "text": "Leo sol",
            "teacher_context": "Actividad ficticia",
            "task_instructions": "Leer palabras breves",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "awaiting_confirmation"
    assert body["requires_teacher_review"] is True
    assert body["task_instructions"] == "Leer palabras breves"
    assert body["evidence"][0]["extracted_content"]["response_text"] == "Leo sol"
    assert body["findings"][0]["evidence_ids"] == [body["evidence"][0]["id"]]
    assert analyzer.calls == 1
    assert repository.assessment is not None
    fetched = client.get(f"/api/v1/assessments/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == body
    assert client.get(f"/api/v1/assessments/{uuid4()}").status_code == 404


def test_png_and_mp3_uploads_accept_valid_bytes_and_zero_findings(
    client_bundle,
) -> None:
    client, _, analyzer = client_bundle
    buffer = BytesIO()
    Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
    frame = b"\xff\xfb\x90\x64" + bytes(413)
    for filename, media_type, data, kind in (
        ("page.png", "image/png", buffer.getvalue(), "image"),
        ("reading.mp3", "audio/mpeg", frame * 10, "audio"),
    ):
        response = client.post(
            "/api/v1/assessments",
            data={"student_id": str(uuid4())},
            files={"files": (filename, data, media_type)},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["findings"] == []
        assert body["evidence"][0]["kind"] == kind
        assert body["warnings"]
    assert analyzer.calls == 2


def test_invalid_upload_never_reaches_analyzer(client_bundle) -> None:
    client, _, analyzer = client_bundle
    response = client.post(
        "/api/v1/assessments",
        data={"student_id": str(uuid4())},
        files={"files": ("page.png", b"fake png", "image/png")},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "http_error"
    assert (
        client.post(
            "/api/v1/assessments", data={"student_id": str(uuid4())}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/assessments",
            data={"student_id": str(uuid4()), "text": "bad\x00text"},
        ).status_code
        == 422
    )
    assert analyzer.calls == 0


def test_completed_worksheet_image_creates_linked_followup(client_bundle) -> None:
    client, repository, analyzer = client_bundle
    parent = client.post(
        "/api/v1/assessments",
        data={"student_id": str(uuid4()), "text": "Leo sol"},
    ).json()
    worksheet_id = uuid4()

    class ReadyWorksheet:
        def get_ready(self, requested):
            if requested != worksheet_id:
                return None
            return (
                WorksheetRead(
                    id=worksheet_id,
                    assessment_id=parent["id"],
                    status="ready",
                    created_at=datetime.now(UTC),
                ),
                Path("private.pdf"),
            )

    client.app.dependency_overrides[get_worksheet_repository] = ReadyWorksheet
    image = BytesIO()
    Image.new("RGB", (8, 8), "white").save(image, format="PNG")
    response = client.post(
        f"/api/v1/worksheets/{worksheet_id}/submissions",
        data={"teacher_observations": "Observación ficticia"},
        files={"file": ("completed.png", image.getvalue(), "image/png")},
    )
    assert response.status_code == 201
    followup = response.json()
    assert followup["parent_assessment_id"] == parent["id"]
    assert followup["student_id"] == parent["student_id"]
    assert followup["status"] == "awaiting_confirmation"
    assert followup["evidence"][0]["kind"] == "worksheet"
    assert analyzer.calls == 2
    assert repository.get(__import__("uuid").UUID(followup["id"])) is not None


def test_completed_worksheet_rejects_non_image(client_bundle) -> None:
    client, _, _ = client_bundle
    parent = client.post(
        "/api/v1/assessments",
        data={"student_id": str(uuid4()), "text": "Leo sol"},
    ).json()
    worksheet_id = uuid4()

    class ReadyWorksheet:
        def get_ready(self, requested):
            if requested != worksheet_id:
                return None
            return (
                WorksheetRead(
                    id=worksheet_id,
                    assessment_id=parent["id"],
                    status="ready",
                    created_at=datetime.now(UTC),
                ),
                Path("private.pdf"),
            )

    client.app.dependency_overrides[get_worksheet_repository] = ReadyWorksheet
    assert (
        client.post(
            f"/api/v1/worksheets/{worksheet_id}/submissions",
            files={"file": ("completed.pdf", b"%PDF-1.4", "application/pdf")},
        ).status_code
        == 415
    )


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (GeminiProcessingError("quota_error"), 503),
        (GeminiProcessingError("authentication_error"), 502),
        (SQLAlchemyError("database unavailable"), 503),
    ],
)
def test_operational_failures_are_safe(client_bundle, error, expected_status) -> None:
    client, _, _ = client_bundle

    class FailingUseCase:
        def execute(self, **kwargs):
            raise error

    client.app.dependency_overrides[get_analyze_evidence] = lambda: FailingUseCase()
    response = client.post(
        "/api/v1/assessments",
        data={"student_id": str(uuid4()), "text": "respuesta ficticia"},
    )
    assert response.status_code == expected_status
    assert "database unavailable" not in response.text
