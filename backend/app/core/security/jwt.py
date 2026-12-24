"""
handler for creating and validating jwt tokens.

we use jwt (json web tokens) for stateless authentication:
- access token: short-lived (15-30 min), used on every request
- refresh token: long-lived (7 days), used to get new access tokens

jwt is nice because:
- stateless: no need to store sessions on the server
- portable: works across distributed systems
- secure: cryptographically signed
"""
from datetime import datetime, timedelta
from typing import Dict, Optional
from uuid import uuid4

from jose import JWTError, jwt

from app.core.config import settings


class JWTHandler:
    """
    handles creating and validating jwt tokens.

    we use the hs256 algorithm (hmac with sha-256) which is standard
    and secure enough for web apps.
    """
    
    def __init__(self):
        """sets up the handler with config from settings."""
        self.secret_key = settings.SECRET_KEY
        self.algorithm = settings.ALGORITHM
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.refresh_token_expire_days = settings.REFRESH_TOKEN_EXPIRE_DAYS
    
    def create_access_token(self, data: Dict[str, any]) -> str:
        """
        creates a jwt access token.

        the token includes:
        - the data we pass in (usually {'sub': user_id})
        - expiration timestamp
        - token type

        args:
            data: data to include in the token payload

        returns:
            str: encoded jwt token

        example:
            >>> handler = jwthandler()
            >>> token = handler.create_access_token({"sub": "user123"})
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        to_encode.update({
            "exp": expire,
            "type": "access",
            "jti": uuid4().hex,
        })
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(self, data: Dict[str, any]) -> str:
        """
        creates a jwt refresh token.

        this lives longer than access tokens.
        we only use it to get new access tokens.

        args:
            data: data to include in the token

        returns:
            str: encoded jwt token
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire_days)
        to_encode.update({
            "exp": expire,
            "type": "refresh",
            # exp has one-second resolution: without an id, two tokens issued in
            # the same second are identical and collide in user_sessions
            "jti": uuid4().hex,
        })
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def decode_token(self, token: str) -> Optional[Dict[str, any]]:
        """
        decodes and validates a jwt token.

        we check:
        - token signature
        - expiration
        - correct format

        args:
            token: jwt token to decode

        returns:
            dict with the token payload, or none if invalid

        example:
            >>> handler = jwthandler()
            >>> token = handler.create_access_token({"sub": "user123"})
            >>> payload = handler.decode_token(token)
            >>> payload["sub"]  # "user123"
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except JWTError:
            # token is invalid, expired, or has a bad signature
            return None
    
    def verify_token(self, token: str, token_type: str = "access") -> bool:
        """
        checks if a token is valid and has the right type.

        args:
            token: jwt token to verify
            token_type: expected type ("access" or "refresh")

        returns:
            bool: true if valid, false otherwise
        """
        payload = self.decode_token(token)
        if payload is None:
            return False
        
        # check that it is the right type
        if payload.get("type") != token_type:
            return False
        
        return True
    
    def get_token_subject(self, token: str) -> Optional[str]:
        """
        extracts the subject (usually user_id) from a token.

        args:
            token: jwt token

        returns:
            str: token subject (user_id), or none if the token is invalid
        """
        payload = self.decode_token(token)
        if payload is None:
            return None
        return payload.get("sub")


# singleton instance to use across the app
# usage: from app.core.security.jwt import jwt_handler
jwt_handler = JWTHandler()
