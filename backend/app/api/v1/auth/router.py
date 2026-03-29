"""
authentication endpoints

we expose:
- POST /register: register a new user
- POST /login: authenticate and generate tokens
- POST /refresh: renew the access token
- POST /logout: close the session

all endpoints return standardized json responses
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_db, get_current_active_user
from app.services.auth_service import AuthService
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    TokenResponse,
    RefreshTokenRequest
)
from app.schemas.user import UserResponse
from app.models.user import User
from app.core.config import settings


router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    """
    registers a new user in the system

    we create the user together with its profile.
    the user can log in right after registering.

    validations:
    - email must be unique
    - password needs at least 8 chars, one uppercase, one lowercase and one number

    returns the created user without the password
    """
    auth_service = AuthService(db)

    try:
        user = auth_service.register(
            email=user_data.email,
            password=user_data.password,
            full_name=user_data.full_name
        )
        return user
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )


@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """
    authenticates a user and generates jwt tokens

    flow:
    1. we validate email and password
    2. we generate an access token (30 min) and a refresh token (7 days)
    3. we create a session in the db

    returns access_token, refresh_token and expires_in (seconds until expiry)
    """
    auth_service = AuthService(db)

    result = auth_service.login(
        email=credentials.email,
        password=credentials.password
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="email o password incorrectos",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user, access_token, refresh_token = result

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60  # convert to seconds
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(token_request: RefreshTokenRequest, db: Session = Depends(get_db)):
    """
    renews the access token using a valid refresh token

    the refresh token must still be valid and not expired.
    we generate a new pair of tokens and invalidate the old one.

    returns new access_token and refresh_token
    """
    auth_service = AuthService(db)

    result = auth_service.refresh_tokens(token_request.refresh_token)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="refresh token invalido o expirado",
            headers={"WWW-Authenticate": "Bearer"}
        )

    new_access_token, new_refresh_token = result

    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token_request: RefreshTokenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    closes the session by invalidating the refresh token

    we require the user to be authenticated (access token in header).
    the refresh token gets deleted from the database.
    """
    auth_service = AuthService(db)
    auth_service.logout(token_request.refresh_token)
    return None


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    closes all sessions for the user

    useful when the user wants to log out from every device
    or after changing their password
    """
    auth_service = AuthService(db)
    auth_service.logout_all(current_user.id)
    return None
