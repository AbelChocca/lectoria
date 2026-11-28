from fastapi import HTTPException
from fastapi.testclient import TestClient

from lectoria.infrastructure.config import Settings
from lectoria.main import create_app


def test_app_starts_and_health_works() -> None:
    app = create_app(Settings(_env_file=None, env="test"))
    with TestClient(app) as client:
        assert app.state.db_engine is not None
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_docs_and_openapi() -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        assert client.get("/docs").status_code == 200
        spec = client.get("/openapi.json").json()
    assert spec["info"]["title"] == "Pasito API"
    assert "/api/v1/health" in spec["paths"]
    assert "get" in spec["paths"]["/api/v1/health"]
    assert "post" in spec["paths"]["/api/v1/assessments"]
    assert "get" in spec["paths"]["/api/v1/assessments/{assessment_id}"]
    request_body = spec["paths"]["/api/v1/assessments"]["post"]["requestBody"]
    assert "multipart/form-data" in request_body["content"]


def test_http_error_has_uniform_shape() -> None:
    app = create_app(Settings(_env_file=None, env="test"))

    @app.get("/test-error")
    def test_error() -> None:
        raise HTTPException(status_code=404, detail="Not found")

    with TestClient(app) as client:
        response = client.get("/test-error")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "http_error", "message": "Not found"}}


def test_request_validation_error_has_uniform_shape() -> None:
    app = create_app(Settings(_env_file=None, env="test"))

    @app.get("/test-validation")
    def test_validation(count: int) -> dict[str, int]:
        return {"count": count}

    with TestClient(app) as client:
        response = client.get("/test-validation?count=bad")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_lifespan_disposes_engine(monkeypatch) -> None:
    from lectoria import main

    class FakeEngine:
        disposed = False

        def dispose(self) -> None:
            self.disposed = True

    engine = FakeEngine()
    monkeypatch.setattr(main, "build_engine", lambda _url: engine)
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert not engine.disposed
    assert engine.disposed
