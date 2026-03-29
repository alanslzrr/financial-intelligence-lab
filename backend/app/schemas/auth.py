"""
pydantic schemas for authentication requests and responses
we validate password strength with custom validators
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator
import re


class UserRegister(BaseModel):
    """data needed to register a new user"""
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)
    full_name: str = Field(min_length=2, max_length=255)

    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        # we check for uppercase, lowercase and a number
        # we dont require symbols to keep it simple for users
        if not re.search(r'[A-Z]', v):
            raise ValueError('la password debe tener al menos una mayuscula')
        if not re.search(r'[a-z]', v):
            raise ValueError('la password debe tener al menos una minuscula')
        if not re.search(r'\d', v):
            raise ValueError('la password debe tener al menos un numero')
        return v

    # examples for fastapi auto docs
    model_config = {"json_schema_extra": {
        "example": {
            "email": "usuario@example.com",
            "password": "Password123",
            "full_name": "Juan Perez"
        }
    }}


class UserLogin(BaseModel):
    """data needed to log in"""
    email: EmailStr
    password: str

    model_config = {"json_schema_extra": {
        "example": {
            "email": "usuario@example.com",
            "password": "Password123"
        }
    }}


class TokenResponse(BaseModel):
    """
    response with jwt tokens after a successful login
    access token is short-lived (30min), refresh token lasts longer (7 days)
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until the access token expires

    model_config = {"json_schema_extra": {
        "example": {
            "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "token_type": "bearer",
            "expires_in": 1800
        }
    }}


class RefreshTokenRequest(BaseModel):
    """request to renew the access token using a refresh token"""
    refresh_token: str

    model_config = {"json_schema_extra": {
        "example": {
            "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
        }
    }}


class PasswordReset(BaseModel):
    """
    reset password using the token sent by email
    the token has a 1 hour ttl
    """
    token: str
    new_password: str = Field(min_length=8, max_length=100)

    @field_validator('new_password')
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        # same validation as registration
        if not re.search(r'[A-Z]', v):
            raise ValueError('la password debe tener al menos una mayuscula')
        if not re.search(r'[a-z]', v):
            raise ValueError('la password debe tener al menos una minuscula')
        if not re.search(r'\d', v):
            raise ValueError('la password debe tener al menos un numero')
        return v

    model_config = {"json_schema_extra": {
        "example": {
            "token": "abc123def456",
            "new_password": "NewPassword123"
        }
    }}


class EmailVerification(BaseModel):
    """verify email using the token sent during registration"""
    token: str

    model_config = {"json_schema_extra": {
        "example": {
            "token": "abc123def456"
        }
    }}
