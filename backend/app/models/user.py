"""
orm models for users and authentication

we define the sqlalchemy models for:
- User: basic user data and auth credentials
- UserProfile: personal preferences and settings (one-to-one with User)
- UserSession: session management and refresh tokens (one-to-many with User)

we keep simple business methods here (like verify_password) but delegate complex logic to services
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from passlib.context import CryptContext

from app.core.database import Base


# we use bcrypt for password hashing, rounds=12 balances security and performance
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class User(Base):
    """
    main user model

    this represents a system user with their auth credentials.
    each user has a profile (UserProfile) and can have multiple
    active sessions (UserSession) and portfolios (Portfolio)

    fields:
        id: auto generated uuid
        email: unique email for login (indexed for fast lookups)
        password_hash: bcrypt hash of the password (we never store plain text)
        full_name: full name
        is_active: flag to disable users without deleting them (soft delete)
        is_verified: whether the email has been verified
        created_at: creation timestamp
        updated_at: last update timestamp
    """
    __tablename__ = "users"
    
    # we use uuid instead of sequential int for the primary key (more secure and scalable)
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # auth credentials
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    
    # basic info
    full_name = Column(String(255), nullable=False)
    
    # status flags
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    
    # automatic timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # relationships
    # one-to-one: each user has one profile
    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    
    # one-to-many: a user can have multiple active sessions
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    
    # one-to-many: a user can have multiple portfolios
    portfolios = relationship("Portfolio", back_populates="user", cascade="all, delete-orphan")
    
    def verify_password(self, password: str) -> bool:
        """
        we check if a password matches the stored hash

        uses bcrypt for a safe comparison that resists timing attacks

        args:
            password: plain text password to verify

        returns:
            true if the password is correct, false otherwise
        """
        return pwd_context.verify(password, self.password_hash)
    
    def __repr__(self) -> str:
        return f"<User(email='{self.email}', active={self.is_active})>"


class UserProfile(Base):
    """
    extended user profile

    we store personal preferences and settings here.
    we keep this separate from User so the users table stays lightweight

    fields:
        id: profile uuid
        user_id: reference to the user (one-to-one)
        currency: preferred currency to display values (USD, EUR, etc)
        timezone: user timezone
        language: interface language (es, en, etc)
        preferences: json with extra preferences (flexible for future features)
    """
    __tablename__ = "user_profiles"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # foreign key to user (one-to-one)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    # user preferences
    currency = Column(String(3), default="USD", nullable=False)  # iso 4217 (3 letters)
    timezone = Column(String(50), default="UTC", nullable=False)  # iana timezone
    language = Column(String(2), default="en", nullable=False)  # iso 639-1 (2 letters)
    
    # we use json for flexible preferences (theme, notifications, etc)
    # this way we avoid creating too many columns for things that may change
    preferences = Column(JSON, default=dict, nullable=False)
    
    # timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # one-to-one relationship with User
    user = relationship("User", back_populates="profile")
    
    def __repr__(self) -> str:
        return f"<UserProfile(user_id='{self.user_id}', currency='{self.currency}')>"


class UserSession(Base):
    """
    user session for refresh token management

    this lets a user have multiple active sessions (web, mobile, etc)
    and we can invalidate them individually for selective logout per device

    fields:
        id: session uuid
        user_id: reference to the user
        refresh_token: refresh token (hashed for security)
        expires_at: when this refresh token expires
        created_at: when the session was created
        last_used_at: last time it was used (for analytics)
    """
    __tablename__ = "user_sessions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # foreign key to user
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # we store the hash, not the original token
    refresh_token = Column(String(500), nullable=False, unique=True, index=True)
    
    # expiration control
    expires_at = Column(DateTime, nullable=False)
    
    # audit timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_used_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # many-to-one relationship with User
    user = relationship("User", back_populates="sessions")
    
    def is_expired(self) -> bool:
        """
        we check if the session has expired

        returns:
            true if expired, false if still valid
        """
        return datetime.utcnow() > self.expires_at
    
    def __repr__(self) -> str:
        return f"<UserSession(user_id='{self.user_id}', expires_at='{self.expires_at}')>"
