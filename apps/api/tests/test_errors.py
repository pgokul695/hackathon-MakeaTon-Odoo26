from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.main import create_app


class SampleValidationModel(BaseModel):
    name: str = Field(..., min_length=3)
    count: int = Field(..., gt=0)


def test_404_error_envelope(client: TestClient):
    response = client.get("/api/v1/non-existent-endpoint")
    assert response.status_code == 404
    data = response.json()
    assert "error" in data
    error = data["error"]
    assert error["code"] == "NOT_FOUND"
    assert "Not Found" in error["message"]
    assert "request_id" in error
    assert error["request_id"] != ""
    assert response.headers.get("X-Request-ID") == error["request_id"]


def test_422_validation_error_envelope():
    app = create_app()
    test_router = APIRouter()

    @test_router.post("/test-validation")
    def sample_endpoint(payload: SampleValidationModel):
        return {"ok": True, "count": payload.count}

    app.include_router(test_router)

    with TestClient(app) as test_client:
        # Send empty payload to trigger 422 validation errors
        response = test_client.post("/test-validation", json={})
        assert response.status_code == 422
        data = response.json()
        assert "error" in data
        error = data["error"]
        assert error["code"] == "VALIDATION_ERROR"
        assert error["message"] == "Request validation failed"
        assert isinstance(error["details"], list)
        assert len(error["details"]) > 0
        assert "request_id" in error
        assert response.headers.get("X-Request-ID") == error["request_id"]


def test_500_unhandled_error_envelope_never_leaks_trace():
    app = create_app()
    test_router = APIRouter()

    @test_router.get("/test-server-error")
    def broken_endpoint():
        raise RuntimeError("Secret internal database password leaked!")

    app.include_router(test_router)

    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.get("/test-server-error")
        assert response.status_code == 500
        data = response.json()
        assert "error" in data
        error = data["error"]
        assert error["code"] == "INTERNAL_SERVER_ERROR"
        # Must NOT leak exception text
        assert "Secret" not in error["message"]
        assert "RuntimeError" not in error["message"]
        assert error["details"] is None
        assert "request_id" in error
        assert response.headers.get("X-Request-ID") == error["request_id"]
