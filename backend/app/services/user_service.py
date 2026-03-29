"""
user service - business logic for user management

this service coordinates user-related operations,
applying validations and business rules before using the repositories
"""
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user import UserRepository
from app.core.security import password_hasher


class UserService:
    """
    service for user operations

    we provide high-level methods to:
    - create users with validations
    - update user information
    - manage profiles
    - delete users

    we use userrepository for data access
    """

    def __init__(self, db: Session):
        """initializes the service with a database session"""
        self.db = db
        self.user_repo = UserRepository(db)

    def create_user(self, email: str, password: str, full_name: str,
                    currency: str = "USD", timezone: str = "UTC",
                    language: str = "en") -> User:
        """
        creates a new user with their profile

        validations we apply:
        - email must not be registered already
        - password gets hashed with bcrypt
        - we create the associated profile automatically

        returns the created user with profile
        raises ValueError if the email already exists
        """
        # check the email is not taken
        existing_user = self.user_repo.get_by_email(email)
        if existing_user:
            raise ValueError(f"el email {email} ya esta registrado")

        # create user with hashed password
        user = User(
            email=email.lower().strip(),
            password_hash=password_hasher.hash_password(password),
            full_name=full_name.strip(),
            is_active=True,
            is_verified=False  # requires email verification
        )

        # profile data
        profile_data = {
            "currency": currency,
            "timezone": timezone,
            "language": language,
            "preferences": {}
        }

        # create user with profile in one transaction
        created_user = self.user_repo.create_with_profile(user, profile_data)

        return created_user

    def get_user_by_id(self, user_id: UUID) -> Optional[User]:
        """
        gets a user by id with their profile loaded

        returns user with profile or none if not found
        """
        user = self.user_repo.get_with_profile(user_id)
        return user

    def get_user_by_email(self, email: str) -> Optional[User]:
        """
        gets a user by email

        returns user or none if not found
        """
        user = self.user_repo.get_by_email(email)
        return user

    def update_user_profile(self, user_id: UUID, **profile_data) -> Optional[User]:
        """
        updates the profile for a user

        profile_data can include currency, timezone, language, preferences

        returns the updated user or none if not found
        """
        # check the user exists
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return None

        # update profile
        updated_profile = self.user_repo.update_profile(user_id, profile_data)
        if updated_profile:
            # reload user with updated profile
            return self.user_repo.get_with_profile(user_id)

        return None

    def update_user_info(self, user_id: UUID, full_name: Optional[str] = None,
                        is_active: Optional[bool] = None) -> Optional[User]:
        """
        updates basic user information

        returns the updated user or none if not found
        """
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return None

        # update the provided fields
        if full_name is not None:
            user.full_name = full_name.strip()
        if is_active is not None:
            user.is_active = is_active

        # save changes
        updated_user = self.user_repo.update(user)
        return updated_user

    def delete_user(self, user_id: UUID) -> bool:
        """
        deletes a user (soft delete - we mark as inactive)

        returns true if deleted, false if not found
        """
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return False

        # instead of deleting, we deactivate (soft delete)
        user.is_active = False
        self.user_repo.update(user)
        return True

    def verify_user_email(self, user_id: UUID) -> bool:
        """
        marks a user email as verified

        returns true if verified, false if not found
        """
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return False

        user.is_verified = True
        self.user_repo.update(user)
        return True

    def list_all_users(self, skip: int = 0, limit: int = 100) -> list[User]:
        """
        lists all users with pagination

        returns a list of users
        """
        users = self.user_repo.get_all(skip=skip, limit=limit)
        return users

    def count_users(self) -> int:
        """
        counts the total number of users in the system

        returns total user count
        """
        count = self.user_repo.count()
        return count
