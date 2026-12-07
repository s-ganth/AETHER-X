
import sys
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime, timezone, timedelta

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend")
)

from app import security
from app.config import COGNITO_CLIENT_ID


def generate_rsa_key():
    return rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )


def create_test_token(private_key, client_id=None):
    now = datetime.now(timezone.utc)

    payload = {
        "sub": "test-user-001",
        "iss": security.COGNITO_ISSUER,
        "token_use": "access",
        "client_id": client_id or COGNITO_CLIENT_ID,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }

    return jwt.encode(
        payload,
        private_key,
        algorithm="RS256",
    )


def test_valid_rsa_signed_token_is_accepted(monkeypatch):
    private_key = generate_rsa_key()

    monkeypatch.setattr(
        security.jwks_client,
        "get_signing_key_from_jwt",
        lambda token: SimpleNamespace(key=private_key.public_key()),
    )

    token = create_test_token(private_key)

    result = security.verify_cognito_token(token)

    assert result["sub"] == "test-user-001"
    assert result["token_use"] == "access"


def test_token_with_invalid_signature_is_rejected(monkeypatch):
    trusted_key = generate_rsa_key()
    attacker_key = generate_rsa_key()

    monkeypatch.setattr(
        security.jwks_client,
        "get_signing_key_from_jwt",
        lambda token: SimpleNamespace(key=trusted_key.public_key()),
    )

    token = create_test_token(attacker_key)

    try:
        security.verify_cognito_token(token)
        assert False, "Invalid signature should be rejected"
    except HTTPException as exc:
        assert exc.status_code == 401


def test_token_with_wrong_client_id_is_rejected(monkeypatch):
    private_key = generate_rsa_key()

    monkeypatch.setattr(
        security.jwks_client,
        "get_signing_key_from_jwt",
        lambda token: SimpleNamespace(key=private_key.public_key()),
    )

    token = create_test_token(
        private_key,
        client_id="wrong-client-id",
    )

    try:
        security.verify_cognito_token(token)
        assert False, "Wrong client ID should be rejected"
    except HTTPException as exc:
        assert exc.status_code == 401
def test_expired_token_is_rejected(monkeypatch):
    private_key = generate_rsa_key()

    monkeypatch.setattr(
        security.jwks_client,
        "get_signing_key_from_jwt",
        lambda token: SimpleNamespace(key=private_key.public_key()),
    )

    now = datetime.now(timezone.utc)

    payload = {
        "sub": "test-user-001",
        "iss": security.COGNITO_ISSUER,
        "token_use": "access",
        "client_id": COGNITO_CLIENT_ID,
        "iat": now - timedelta(minutes=10),
        "exp": now - timedelta(minutes=5),
    }

    token = jwt.encode(
        payload,
        private_key,
        algorithm="RS256",
    )

    try:
        security.verify_cognito_token(token)
        assert False, "Expired token should be rejected"
    except HTTPException as exc:
        assert exc.status_code == 401


def test_id_token_is_rejected(monkeypatch):
    private_key = generate_rsa_key()

    monkeypatch.setattr(
        security.jwks_client,
        "get_signing_key_from_jwt",
        lambda token: SimpleNamespace(key=private_key.public_key()),
    )

    now = datetime.now(timezone.utc)

    payload = {
        "sub": "test-user-001",
        "iss": security.COGNITO_ISSUER,
        "token_use": "id",
        "client_id": COGNITO_CLIENT_ID,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }

    token = jwt.encode(
        payload,
        private_key,
        algorithm="RS256",
    )

    try:
        security.verify_cognito_token(token)
        assert False, "ID token should be rejected"
    except HTTPException as exc:
        assert exc.status_code == 401
def test_missing_cognito_configuration_returns_500(monkeypatch):
    monkeypatch.setattr(
        security,
        "COGNITO_USER_POOL_ID",
        None,
    )
    monkeypatch.setattr(
        security,
        "COGNITO_CLIENT_ID",
        None,
    )
    monkeypatch.setattr(
        security,
        "jwks_client",
        None,
    )

    try:
        security.verify_cognito_token("test-token")
        assert False, "Missing configuration should be rejected"
    except HTTPException as exc:
        assert exc.status_code == 500
        assert exc.detail == "Authentication configuration is missing."
