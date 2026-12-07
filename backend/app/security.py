
import logging

import jwt
from jwt import PyJWKClient
from fastapi import HTTPException, status

from app.config import (
    COGNITO_REGION,
    COGNITO_USER_POOL_ID,
    COGNITO_CLIENT_ID,
)

logger = logging.getLogger(__name__)

COGNITO_ISSUER = (
    f"https://cognito-idp.{COGNITO_REGION}.amazonaws.com/"
    f"{COGNITO_USER_POOL_ID}"
)

JWKS_URL = f"{COGNITO_ISSUER}/.well-known/jwks.json"

jwks_client = (
    PyJWKClient(JWKS_URL)
    if COGNITO_USER_POOL_ID
    else None
)


def verify_cognito_token(token: str) -> dict:
    if (
    not COGNITO_USER_POOL_ID
    or not COGNITO_CLIENT_ID
    or jwks_client is None
):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication configuration is missing.",
        )

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(token)

        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=COGNITO_ISSUER,
            options={
                "verify_aud": False,
                "require": ["exp", "iat", "iss"],
            },
        )

        if payload.get("token_use") != "access":
            raise jwt.InvalidTokenError("Access token required")

        if payload.get("client_id") != COGNITO_CLIENT_ID:
            raise jwt.InvalidTokenError("Invalid app client")

        if not payload.get("sub"):
            raise jwt.InvalidTokenError("Missing user identifier")

        return payload

    except jwt.PyJWTError:
        logger.warning("Cognito token validation failed")

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
