"""
authentication service - business logic for auth

we coordinate the full authentication flow:
- registering new users
- login and jwt token generation
- renewing access tokens
- logout and session invalidation
- email verification (optional)
- password change

this service uses:
- userrepository for data access
- passwordhasher to hash passwords
- jwthandler for jwt tokens
"""
from typing import Optional, Tuple
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models.user import User, UserSession
from app.repositories.user import UserRepository
from app.core.security import password_hasher, jwt_handler
from app.core.config import settings


class AuthService:
    """
    service for authentication operations

    we provide high-level methods to:
    - register users with a profile
    - authenticate and generate tokens
    - renew tokens
    - manage sessions
    """

    def __init__(self, db: Session):
        """initializes the service with a database session"""
        self.db = db
        self.user_repo = UserRepository(db)

    def register(self, email: str, password: str, full_name: str,
                 currency: str = "USD", timezone: str = "UTC",
                 language: str = "en") -> User:
        """
        registers a new user with their profile

        flow:
        1. we check the email is not taken
        2. we hash the password with bcrypt
        3. we create user and profile in an atomic transaction

        returns the created user
        raises ValueError if the email is already registered
        """
        # normalize email
        email = email.lower().strip()

        # check email is unique
        existing = self.user_repo.get_by_email(email)
        if existing:
            raise ValueError(f"el email {email} ya esta registrado")

        # create user with hashed password
        user = User(
            email=email,
            password_hash=password_hasher.hash_password(password),
            full_name=full_name.strip(),
            is_active=True,
            is_verified=False
        )

        # profile data
        profile_data = {
            "currency": currency.upper(),
            "timezone": timezone,
            "language": language,
            "preferences": {}
        }

        # create in a transaction
        created_user = self.user_repo.create_with_profile(user, profile_data)

        return created_user

    def authenticate(self, email: str, password: str) -> Optional[User]:
        """
        authenticates a user by email and password

        we check:
        - the user exists
        - the password is correct
        - the user is active

        returns the authenticated user or none if it fails
        """
        # find user
        user = self.user_repo.get_by_email(email.lower().strip())

        if not user:
            return None

        # check the user is active
        if not user.is_active:
            return None

        # verify password
        if not user.verify_password(password):
            return None

        return user

    def login(self, email: str, password: str) -> Optional[Tuple[User, str, str]]:
        """
        performs full login and generates tokens

        flow:
        1. we authenticate the user
        2. we generate an access token
        3. we generate a refresh token
        4. we create a session in the db

        returns a tuple (user, access_token, refresh_token) or none if it fails
        """
        # authenticate
        user = self.authenticate(email, password)
        if not user:
            return None

        # generate tokens
        token_data = {"sub": str(user.id)}
        access_token = jwt_handler.create_access_token(token_data)
        refresh_token = jwt_handler.create_refresh_token(token_data)

        # calculate refresh token expiration
        expires_at = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        # create session
        self.user_repo.create_session(user.id, refresh_token, expires_at)

        return user, access_token, refresh_token

    def refresh_tokens(self, refresh_token: str) -> Optional[Tuple[str, str]]:
        """
        renews tokens using a valid refresh token

        flow:
        1. we decode and validate the refresh token
        2. we check the session exists
        3. we generate new tokens
        4. we update the session with the new refresh token

        returns a tuple (new_access_token, new_refresh_token) or none if it fails
        """
        # decode token
        payload = jwt_handler.decode_token(refresh_token)
        if not payload:
            return None

        # check it is a refresh token
        if payload.get("type") != "refresh":
            return None

        # get user_id
        user_id_str = payload.get("sub")
        if not user_id_str:
            return None

        try:
            user_id = UUID(user_id_str)
        except ValueError:
            return None

        # check the user exists and is active
        user = self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            return None

        # check the session exists and has not expired
        session = self.user_repo.get_session_by_token(refresh_token)
        if not session or session.is_expired():
            return None

        # generate new tokens
        token_data = {"sub": str(user.id)}
        new_access_token = jwt_handler.create_access_token(token_data)
        new_refresh_token = jwt_handler.create_refresh_token(token_data)

        # update session
        self.user_repo.update_session_token(session.id, new_refresh_token)

        return new_access_token, new_refresh_token

    def logout(self, refresh_token: str) -> bool:
        """
        closes the session by invalidating the refresh token

        returns true if the session was closed, false if it did not exist
        """
        session = self.user_repo.get_session_by_token(refresh_token)
        if not session:
            return False

        # invalidate session
        self.user_repo.invalidate_session(session.id)
        return True

    def logout_all(self, user_id: UUID) -> int:
        """
        closes all sessions for a user

        useful when the user changes their password or wants
        to log out from all devices

        returns the number of sessions closed
        """
        return self.user_repo.invalidate_all_sessions(user_id)

    def get_user_from_token(self, access_token: str) -> Optional[User]:
        """
        gets the user from an access token

        we use this mainly in the authentication middleware

        returns the user or none if the token is invalid
        """
        # decode token
        payload = jwt_handler.decode_token(access_token)
        if not payload:
            return None

        # check it is an access token
        if payload.get("type") != "access":
            return None

        # get user_id
        user_id_str = payload.get("sub")
        if not user_id_str:
            return None

        try:
            user_id = UUID(user_id_str)
        except ValueError:
            return None

        # find active user
        user = self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            return None

        return user

    def change_password(self, user_id: UUID, current_password: str,
                        new_password: str) -> bool:
        """
        changes the password for a user

        we verify the current password before changing.
        we invalidate all existing sessions for security.

        returns true if changed, false if the current password is wrong
        """
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return False

        # verify current password
        if not user.verify_password(current_password):
            return False

        # update password
        user.password_hash = password_hasher.hash_password(new_password)
        self.user_repo.update(user)

        # invalidate all sessions for security
        self.user_repo.invalidate_all_sessions(user_id)

        return True

    def verify_email(self, user_id: UUID) -> bool:
        """
        marks a user email as verified

        in this system email verification is optional,
        the user can use the system without verifying

        returns true if verified, false if the user does not exist
        """
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return False

        user.is_verified = True
        self.user_repo.update(user)
        return True
