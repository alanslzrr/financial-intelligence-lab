"""
fastapi dependencies for endpoint injection.

we provide:
- get_db: database session
- get_current_user: authenticated user from jwt
- get_current_active_user: authenticated and active user

usage in endpoints:
    @router.get("/me")
    def get_profile(current_user: User = Depends(get_current_active_user)):
        return current_user
"""
from typing import Generator
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database.session import SessionLocal
from app.core.security import jwt_handler
from app.models.user import User
from app.repositories.user import UserRepository


# http bearer security scheme to extract the token
# this makes swagger ui show the authorize button
security = HTTPBearer()


def get_db() -> Generator[Session, None, None]:
    """
    dependency that provides a database session.

    we use the generator pattern to make sure the session
    closes properly after each request.

    yields:
        sqlalchemy session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """
    dependency that extracts and validates the user from the jwt token.

    flow:
    1. extracts the token from the authorization header
    2. decodes and validates the jwt
    3. looks up the user in the db
    4. checks that the user exists

    args:
        credentials: bearer token from the header
        db: database session

    returns:
        authenticated user

    raises:
        HTTPException 401: if the token is invalid or the user doesnt exist
    """
    # we define the exception once so we can reuse it
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="credenciales invalidas",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # extract the token
    token = credentials.credentials
    
    # decode the jwt
    payload = jwt_handler.decode_token(token)
    if payload is None:
        raise credentials_exception
    
    # make sure its an access token (not refresh)
    if payload.get("type") != "access":
        raise credentials_exception
    
    # get the user_id from the payload
    user_id_str: str = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception
    
    # look up the user
    user_repo = UserRepository(db)
    try:
        from uuid import UUID
        user_id = UUID(user_id_str)
        user = user_repo.get_by_id(user_id)
    except (ValueError, TypeError):
        raise credentials_exception
    
    if user is None:
        raise credentials_exception
    
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    dependency that checks the user is active.

    this extends get_current_user by adding is_active validation.
    we use this in endpoints that need an active user.

    args:
        current_user: user from the token

    returns:
        active user

    raises:
        HTTPException 403: if the user is deactivated
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="usuario desactivado"
        )
    return current_user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
    db: Session = Depends(get_db)
) -> User | None:
    """
    optional dependency that returns the user if theres a valid token, none otherwise.

    this is useful for endpoints that behave differently depending
    on whether the user is authenticated or not.

    args:
        credentials: optional bearer token
        db: database session

    returns:
        user if theres a valid token, none otherwise
    """
    if credentials is None:
        return None
    
    try:
        token = credentials.credentials
        payload = jwt_handler.decode_token(token)
        
        if payload is None or payload.get("type") != "access":
            return None
        
        user_id_str = payload.get("sub")
        if not user_id_str:
            return None
        
        from uuid import UUID
        user_repo = UserRepository(db)
        user = user_repo.get_by_id(UUID(user_id_str))
        
        return user if user and user.is_active else None
        
    except Exception:
        return None

