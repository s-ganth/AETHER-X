
import sys
from pathlib import Path

from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

from app.main import create_app
import app.api.auth as auth_module


def test_me_requires_authentication():
    test_app = create_app(initialize_database=False)

    with TestClient(test_app) as client:
        response = client.get("/api/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_me_returns_authenticated_user(monkeypatch):
    test_app = create_app(initialize_database=False)

    def mock_verify_token(token):
        assert token == "test-access-token"

        return {
            "sub": "test-user-001",
            "username": "testuser",
            "token_use": "access",
        }

    monkeypatch.setattr(
        auth_module,
        "verify_cognito_token",
        mock_verify_token,
    )

    with TestClient(test_app) as client:
        response = client.get(
            "/api/me",
            headers={
                "Authorization": "Bearer test-access-token"
            },
        )

    assert response.status_code == 200
    assert response.json() == {
        "authenticated": True,
        "user_id": "test-user-001",
        "username": "testuser",
        "token_use": "access",
    }


def test_me_rejects_invalid_token(monkeypatch):
    test_app = create_app(initialize_database=False)

    def mock_invalid_token(token):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
        )

    monkeypatch.setattr(
        auth_module,
        "verify_cognito_token",
        mock_invalid_token,
    )

    with TestClient(test_app) as client:
        response = client.get(
            "/api/me",
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

    assert response.status_code == 401
