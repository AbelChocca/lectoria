from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from lectoria.agents.pedagogical import WorksheetGenerationError
from lectoria.api.assessments import (
    get_generate_worksheet,
    get_repository,
    get_worksheet_repository,
)
from lectoria.domain.schemas import (
    AssessmentRead,
    AssessmentStatus,
    Finding,
    WorksheetRead,
)
from lectoria.infrastructure.assessment_repository import effective_findings
from lectoria.infrastructure.config import Settings
from lectoria.main import create_app


class FakeAssessments:
    def __init__(self):
        evidence_id = uuid4()
        self.assessment = AssessmentRead(
            id=uuid4(),
            student_id=uuid4(),
            status="awaiting_confirmation",
            findings=[
                Finding(
                    category="fluidez",
                    observation="Lectura entrecortada",
                    evidence_ids=[evidence_id],
                    supporting_excerpt="sol",
                ),
                Finding(
                    category="escritura",
                    observation="Escribe sapo",
                    evidence_ids=[evidence_id],
                    supporting_excerpt="sapo",
                ),
            ],
            created_at=datetime.now(UTC),
        )
        self.original = self.assessment.findings.copy()
        self.confirmation = None

    def get(self, assessment_id):
        return self.assessment if assessment_id == self.assessment.id else None

    def confirm(self, assessment_id, review):
        if self.get(assessment_id) is None:
            raise LookupError
        if self.assessment.status != "awaiting_confirmation":
            raise ValueError("Already confirmed")
        if {item.index for item in review.decisions} != set(range(2)):
            raise ValueError("Every finding must have a decision")
        self.confirmation = review
        self.assessment = self.assessment.model_copy(
            update={
                "status": AssessmentStatus.CONFIRMED,
                "requires_teacher_review": False,
                "findings": effective_findings(
                    self.original, review.model_dump(mode="json")
                ),
            }
        )
        return self.assessment


class FakeGenerator:
    def __init__(self, assessment_id):
        self.assessment_id = assessment_id
        self.calls = 0
        self.error = None
        self.result = WorksheetRead(
            id=uuid4(),
            assessment_id=assessment_id,
            status="ready",
            created_at=datetime.now(UTC),
        )

    def execute(self, assessment_id):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


class FakeWorksheets:
    def __init__(self, result, path):
        self.result = result
        self.path = path

    def get_ready(self, worksheet_id):
        return (self.result, self.path) if worksheet_id == self.result.id else None


@pytest.fixture
def bundle(tmp_path: Path):
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            worksheet_dir=tmp_path,
        )
    )
    assessments = FakeAssessments()
    generator = FakeGenerator(assessments.assessment.id)
    pdf = tmp_path / f"{generator.result.id}.pdf"
    canvas = Canvas(str(pdf), pagesize=A4)
    canvas.drawString(40, 800, f"Ficha/sesión: {generator.result.id}")
    canvas.showPage()
    canvas.save()
    worksheets = FakeWorksheets(generator.result, pdf)
    app.dependency_overrides[get_repository] = lambda: assessments
    app.dependency_overrides[get_generate_worksheet] = lambda: generator
    app.dependency_overrides[get_worksheet_repository] = lambda: worksheets
    with TestClient(app) as client:
        yield client, assessments, generator, worksheets


def test_teacher_can_correct_and_discard_without_changing_originals(bundle):
    client, assessments, _, _ = bundle
    assessment_id = assessments.assessment.id
    response = client.post(
        f"/api/v1/assessments/{assessment_id}/confirm",
        json={
            "decisions": [
                {
                    "index": 0,
                    "action": "correct",
                    "corrected_observation": "Lectura oral con pausas",
                },
                {"index": 1, "action": "discard"},
            ],
            "teacher_notes": "Revisión ficticia",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "confirmed"
    assert len(body["findings"]) == 1
    assert body["findings"][0]["observation"] == "Lectura oral con pausas"
    assert assessments.original[0].observation == "Lectura entrecortada"
    assert (
        assessments.original[0].evidence_ids
        == assessments.assessment.findings[0].evidence_ids
    )


def test_confirmation_rejects_missing_decisions(bundle):
    client, assessments, _, _ = bundle
    response = client.post(
        f"/api/v1/assessments/{assessments.assessment.id}/confirm",
        json={"decisions": [{"index": 0, "action": "approve"}]},
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "code,status",
    [
        ("not_confirmed", 409),
        ("no_findings", 422),
        ("references_required", 422),
        ("reservation_lost", 409),
        ("quota_error", 429),
        ("timeout", 504),
        ("pdf_error", 502),
    ],
)
def test_worksheet_errors_are_controlled(bundle, code, status):
    client, assessments, generator, _ = bundle
    generator.error = WorksheetGenerationError(code)
    response = client.post(f"/api/v1/assessments/{assessments.assessment.id}/worksheet")
    assert response.status_code == status
    assert response.json()["error"]["code"] == "http_error"


def test_unexpected_error_keeps_http_response_generic(bundle):
    client, assessments, generator, _ = bundle
    generator.error = RuntimeError("synthetic secret or student response")
    response = client.post(f"/api/v1/assessments/{assessments.assessment.id}/worksheet")
    assert response.status_code == 502
    assert "synthetic secret" not in response.text
    assert "student response" not in response.text


def test_worksheet_response_and_private_pdf_download(bundle):
    client, assessments, generator, worksheets = bundle
    url = f"/api/v1/assessments/{assessments.assessment.id}/worksheet"
    first = client.post(url)
    second = client.post(url)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert "storage_path" not in first.json()
    download = client.get(f"/api/v1/worksheets/{generator.result.id}/download")
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")
    assert client.get(f"/api/v1/worksheets/{uuid4()}/download").status_code == 404
    worksheets.path.write_bytes(b"%PDF-1.4\ninvalid")
    assert (
        client.get(f"/api/v1/worksheets/{generator.result.id}/download").status_code
        == 503
    )
    worksheets.path = Path("/outside/private.pdf")
    assert (
        client.get(f"/api/v1/worksheets/{generator.result.id}/download").status_code
        == 503
    )


def test_openapi_includes_new_routes(bundle):
    client, _, _, _ = bundle
    paths = client.get("/openapi.json").json()["paths"]
    for path in (
        "/api/v1/assessments/{assessment_id}/confirm",
        "/api/v1/assessments/{assessment_id}/worksheet",
        "/api/v1/worksheets/{worksheet_id}/download",
    ):
        assert path in paths
