
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.security import verify_cognito_token

router = APIRouter(prefix="/api", tags=["Authentication"])

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return verify_cognito_token(credentials.credentials)


@router.get("/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user),
):
    return {
        "authenticated": True,
        "user_id": current_user["sub"],
        "username": current_user.get("username"),
        "token_use": current_user["token_use"],
    }
