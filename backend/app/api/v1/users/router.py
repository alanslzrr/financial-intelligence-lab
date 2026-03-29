"""
user endpoints

we expose:
- GET /me: get the authenticated user profile
- PUT /me: update profile
- PUT /me/password: change password

all endpoints require authentication
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_db, get_current_active_user
from app.services.user_service import UserService
from app.services.auth_service import AuthService
from app.schemas.user import UserProfileResponse, UserUpdate, PasswordChange
from app.models.user import User


router = APIRouter(prefix="/users", tags=["Usuarios"])


@router.get("/me", response_model=UserProfileResponse)
def get_current_user_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    gets the full profile of the authenticated user

    we include basic user info and profile preferences

    returns user data with complete profile
    """
    user_service = UserService(db)
    user_with_profile = user_service.get_user_by_id(current_user.id)

    if not user_with_profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="usuario no encontrado"
        )

    # build response with profile
    profile_data = {
        "currency": "USD",
        "timezone": "UTC",
        "language": "en",
        "preferences": {}
    }

    if user_with_profile.profile:
        profile_data = {
            "currency": user_with_profile.profile.currency,
            "timezone": user_with_profile.profile.timezone,
            "language": user_with_profile.profile.language,
            "preferences": user_with_profile.profile.preferences or {}
        }

    return UserProfileResponse(
        id=user_with_profile.id,
        email=user_with_profile.email,
        full_name=user_with_profile.full_name,
        is_active=user_with_profile.is_active,
        is_verified=user_with_profile.is_verified,
        created_at=user_with_profile.created_at,
        updated_at=user_with_profile.updated_at,
        profile=profile_data
    )


@router.put("/me", response_model=UserProfileResponse)
def update_current_user(
    update_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    updates the authenticated user profile

    we only update the fields that are sent (patch semantics)

    updatable fields:
    - full_name
    - currency: preferred currency (iso 4217)
    - timezone (iana)
    - language (iso 639-1)
    - preferences: extra preferences as json
    """
    user_service = UserService(db)

    # separate user fields from profile fields
    user_fields = {}
    profile_fields = {}

    if update_data.full_name is not None:
        user_fields["full_name"] = update_data.full_name

    if update_data.currency is not None:
        profile_fields["currency"] = update_data.currency
    if update_data.timezone is not None:
        profile_fields["timezone"] = update_data.timezone
    if update_data.language is not None:
        profile_fields["language"] = update_data.language
    if update_data.preferences is not None:
        profile_fields["preferences"] = update_data.preferences

    # update user fields if any
    if user_fields:
        user_service.update_user_info(current_user.id, **user_fields)

    # update profile fields if any
    if profile_fields:
        user_service.update_user_profile(current_user.id, **profile_fields)

    # get the updated user
    updated_user = user_service.get_user_by_id(current_user.id)

    profile_data = {
        "currency": "USD",
        "timezone": "UTC",
        "language": "en",
        "preferences": {}
    }

    if updated_user.profile:
        profile_data = {
            "currency": updated_user.profile.currency,
            "timezone": updated_user.profile.timezone,
            "language": updated_user.profile.language,
            "preferences": updated_user.profile.preferences or {}
        }

    return UserProfileResponse(
        id=updated_user.id,
        email=updated_user.email,
        full_name=updated_user.full_name,
        is_active=updated_user.is_active,
        is_verified=updated_user.is_verified,
        created_at=updated_user.created_at,
        updated_at=updated_user.updated_at,
        profile=profile_data
    )


@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    password_data: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    changes the password of the authenticated user

    we require the current password to verify identity.
    after the change, all sessions are invalidated for security.

    validations:
    - current password must be correct
    - new password needs min 8 chars, one uppercase, one lowercase and one number
    """
    auth_service = AuthService(db)

    success = auth_service.change_password(
        user_id=current_user.id,
        current_password=password_data.current_password,
        new_password=password_data.new_password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="password actual incorrecta"
        )

    return None
