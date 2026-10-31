from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import create_app


def test_liveness_endpoint(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "environment" in data
    assert "timestamp" in data
    assert "X-Request-ID" in response.headers


def test_readiness_endpoint_success(client: TestClient):
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["database"] == "connected"
    assert "timestamp" in data


def test_readiness_endpoint_failure():
    app = create_app()

    def failing_get_db():
        mock_db = MagicMock()
        mock_db.execute.side_effect = Exception("DB Connection refused")
        yield mock_db

    app.dependency_overrides[get_db] = failing_get_db

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health/ready")
        assert response.status_code == 503
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "DATABASE_UNAVAILABLE"
        assert data["error"]["message"] == "Database connectivity check failed"
        assert "request_id" in data["error"]
