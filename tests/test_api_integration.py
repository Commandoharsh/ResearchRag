from uuid import uuid4

from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def _auth_headers():
    email = f"api-integration-{uuid4().hex}@example.com"
    password = "ResearchRAG-Test-Password-123"
    registered = client.post(
        "/auth/register",
        json={"email": email, "password": password},
    )
    assert registered.status_code == 200
    login = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["project"] == "ResearchRAG"


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert "status" in response.json()


def test_invalid_query():
    response = client.post(
        "/query",
        json={"question": ""},
        headers=_auth_headers(),
    )
    assert response.status_code == 422


def test_missing_question():
    response = client.post(
        "/query",
        json={},
        headers=_auth_headers(),
    )
    assert response.status_code == 422


def test_invalid_file_type():
    response = client.post(
        "/index/pdf",
        files={
            "file": (
                "test.exe",
                b"this is an unsupported file",
                "application/octet-stream",
            )
        },
        headers=_auth_headers(),
    )
    assert response.status_code == 400
