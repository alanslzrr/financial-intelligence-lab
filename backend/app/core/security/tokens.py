"""
token generators for email verification and password reset.

these tokens are different from jwt:
- we store them in the database
- they are single-use
- they have a specific ttl (time to live)
- they are url-safe so we can send them by email

we use python's secrets module which is cryptographically secure.
"""
import secrets
import hmac
import hashlib
from datetime import datetime, timedelta
from typing import Tuple

from app.core.config import settings


def hash_refresh_token(refresh_token: str) -> str:
    """
    Hash a refresh token before it touches the database.

    I still need deterministic lookup during refresh/logout, so this uses an
    HMAC with the app secret instead of bcrypt's random salt.
    """
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        refresh_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_verification_token(length: int = 32) -> str:
    """
    generates a random token for email verification.

    the token is cryptographically secure and url-safe (no special characters).

    args:
        length: number of bytes for the token (default 32 = 43 base64 characters)

    returns:
        str: random url-safe token

    example:
        >>> token = generate_verification_token()
        >>> len(token)  # ~43 characters
        >>> token  # 'x7k8m2nq...' (url-safe)
    """
    return secrets.token_urlsafe(length)


def generate_reset_token(length: int = 32) -> str:
    """
    generates a random token for password reset.

    same mechanism as verification_token but semantically different.
    they could have different lengths or features in the future.

    args:
        length: number of bytes for the token

    returns:
        str: random url-safe token
    """
    return secrets.token_urlsafe(length)


def verify_token_expiration(created_at: datetime, ttl_hours: int) -> bool:
    """
    checks if a token has expired.

    args:
        created_at: timestamp of when the token was created
        ttl_hours: time to live in hours

    returns:
        bool: true if the token is still valid, false if expired

    example:
        >>> from datetime import datetime
        >>> created = datetime.utcnow()
        >>> verify_token_expiration(created, 24)  # true (just created)
        >>> old_time = datetime.utcnow() - timedelta(hours=25)
        >>> verify_token_expiration(old_time, 24)  # false (expired)
    """
    expiration_time = created_at + timedelta(hours=ttl_hours)
    return datetime.utcnow() <= expiration_time


def generate_token_with_expiration(ttl_hours: int = 24, length: int = 32) -> Tuple[str, datetime]:
    """
    generates a token and calculates its expiration time.

    handy for creating a token and its expiration in one call.

    args:
        ttl_hours: time to live in hours (default 24)
        length: token length

    returns:
        tuple[str, datetime]: (token, expiration_datetime)

    example:
        >>> token, expires_at = generate_token_with_expiration(24)
        >>> # store in db: {token: token, expires_at: expires_at}
    """
    token = secrets.token_urlsafe(length)
    expires_at = datetime.utcnow() + timedelta(hours=ttl_hours)
    return token, expires_at


# recommended ttl constants (in hours)
EMAIL_VERIFICATION_TTL = 48  # 2 days to verify email
PASSWORD_RESET_TTL = 1  # 1 hour for password reset (more secure)
