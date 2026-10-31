import uuid

from fastapi.testclient import TestClient


def test_request_id_generated_when_absent(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    req_id = response.headers.get("X-Request-ID")
    assert req_id is not None
    # Validate it is a valid UUID
    parsed = uuid.UUID(req_id)
    assert parsed.version == 4


def test_request_id_propagated_when_provided(client: TestClient):
    custom_id = "req-custom-trace-987654321"
    response = client.get("/api/v1/health", headers={"X-Request-ID": custom_id})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == custom_id


def test_request_id_in_error_matches_header(client: TestClient):
    custom_id = "req-error-trace-112233"
    response = client.get("/api/v1/unknown-path", headers={"X-Request-ID": custom_id})
    assert response.status_code == 404
    assert response.headers.get("X-Request-ID") == custom_id
    data = response.json()
    assert data["error"]["request_id"] == custom_id
