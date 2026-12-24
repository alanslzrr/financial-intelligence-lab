"""
user repository

extends the base repository with user-specific methods like
searching by email, managing profiles and handling sessions
"""
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.repositories.base import BaseRepository
from app.models.user import User, UserProfile, UserSession
from app.core.security.tokens import hash_refresh_token


class UserRepository(BaseRepository[User]):
    """repository for user-related operations"""

    def __init__(self, db: Session):
        """initialize the user repository"""
        super().__init__(User, db)

    def get_by_email(self, email: str) -> Optional[User]:
        """
        find a user by email (case-insensitive)

        args:
            email: user email

        returns:
            user if found, none otherwise
        """
        return self.db.query(User).filter(
            # not ilike: '_' and '%' are valid in an address and would match as wildcards
            func.lower(User.email) == email.lower()
        ).first()

    def get_with_profile(self, user_id: UUID) -> Optional[User]:
        """
        get user with their profile loaded via eager loading

        we use joinedload to avoid the n+1 problem

        args:
            user_id: user id

        returns:
            user with profile loaded
        """
        return self.db.query(User).options(
            joinedload(User.profile)
        ).filter(User.id == user_id).first()

    def create_with_profile(self, user: User, profile_data: dict) -> User:
        """
        create a user and their profile in a single atomic transaction

        args:
            user: user instance to create
            profile_data: profile data dict

        returns:
            created user with profile
        """
        try:
            # create user
            self.db.add(user)
            self.db.flush()  # flush to get user.id without committing

            # create associated profile
            profile = UserProfile(
                user_id=user.id,
                **profile_data
            )
            self.db.add(profile)

            # commit both
            self.db.commit()
            self.db.refresh(user)

            return user
        except Exception as e:
            self.db.rollback()
            raise e

    def update_profile(self, user_id: UUID, profile_data: dict) -> Optional[UserProfile]:
        """
        update a user profile

        args:
            user_id: user id
            profile_data: data to update

        returns:
            updated profile or none if not found
        """
        profile = self.db.query(UserProfile).filter(
            UserProfile.user_id == user_id
        ).first()

        if not profile:
            return None

        for key, value in profile_data.items():
            if hasattr(profile, key):
                setattr(profile, key, value)

        self.db.commit()
        self.db.refresh(profile)
        return profile

    def create_session(self, user_id: UUID, refresh_token: str, expires_at: datetime) -> UserSession:
        """
        create a new session for the user

        args:
            user_id: user id
            refresh_token: refresh token string
            expires_at: when the session expires

        returns:
            created session
        """
        session = UserSession(
            user_id=user_id,
            refresh_token=hash_refresh_token(refresh_token),
            expires_at=expires_at
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def get_session_by_token(self, refresh_token: str) -> Optional[UserSession]:
        """
        find a session by its refresh token

        args:
            refresh_token: refresh token string

        returns:
            session if found, none otherwise
        """
        return self.db.query(UserSession).filter(
            UserSession.refresh_token == hash_refresh_token(refresh_token)
        ).first()

    def get_active_sessions(self, user_id: UUID) -> List[UserSession]:
        """
        get all active (not expired) sessions for a user

        args:
            user_id: user id

        returns:
            list of active sessions
        """
        return self.db.query(UserSession).filter(
            UserSession.user_id == user_id,
            UserSession.expires_at > datetime.utcnow()
        ).all()

    def delete_session(self, session_id: UUID) -> bool:
        """
        delete a session (logout)

        args:
            session_id: session id

        returns:
            true if deleted, false if not found
        """
        session = self.db.query(UserSession).filter(
            UserSession.id == session_id
        ).first()

        if session:
            self.db.delete(session)
            self.db.commit()
            return True
        return False

    def delete_all_sessions(self, user_id: UUID) -> int:
        """
        delete all sessions for a user (global logout)

        args:
            user_id: user id

        returns:
            number of deleted sessions
        """
        count = self.db.query(UserSession).filter(
            UserSession.user_id == user_id
        ).delete()
        self.db.commit()
        return count

    def update_session_token(self, session_id: UUID, new_refresh_token: str) -> Optional[UserSession]:
        """
        update the refresh token for a session

        we use this when renewing the token

        args:
            session_id: session id
            new_refresh_token: new token value

        returns:
            updated session or none
        """
        session = self.db.query(UserSession).filter(
            UserSession.id == session_id
        ).first()

        if session:
            session.refresh_token = hash_refresh_token(new_refresh_token)
            session.last_used_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(session)
            return session
        return None

    def invalidate_session(self, session_id: UUID) -> bool:
        """
        invalidate a session by deleting it from the database

        args:
            session_id: session id

        returns:
            true if invalidated, false if not found
        """
        return self.delete_session(session_id)

    def invalidate_all_sessions(self, user_id: UUID) -> int:
        """
        invalidate all sessions for a user

        this is an alias for delete_all_sessions for semantic consistency

        args:
            user_id: user id

        returns:
            number of invalidated sessions
        """
        return self.delete_all_sessions(user_id)
