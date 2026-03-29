"""
password hashing and verification.

we use bcrypt which is the industry standard for password hashing.
bcrypt features:
- automatic random salt (prevents rainbow table attacks)
- adjustable cost factor (resists brute force)
- designed specifically for passwords (intentionally slow)
"""
from passlib.context import CryptContext


class PasswordHasher:
    """
    handles password hashing and verification using bcrypt.

    we use a cost factor of 12 which is a good balance for academic projects:
    - secure enough for production
    - not so slow that it hurts the dev experience

    for enterprise production you could bump it to 13-14.
    """
    
    def __init__(self, cost_factor: int = 12):
        """
        sets up the bcrypt context.

        args:
            cost_factor: number of bcrypt rounds (default 12).
                        each increase doubles the processing time.
        """
        self.pwd_context = CryptContext(
            schemes=["bcrypt"],
            deprecated="auto",
            bcrypt__rounds=cost_factor
        )
    
    def hash_password(self, password: str) -> str:
        """
        generates a bcrypt hash of the password.

        the hash includes the salt automatically, so each hash
        is unique even for the same password.

        args:
            password: plain text password

        returns:
            str: bcrypt hash (60 characters)

        example:
            >>> hasher = passwordhasher()
            >>> hash1 = hasher.hash_password("securepass123")
            >>> hash2 = hasher.hash_password("securepass123")
            >>> hash1 != hash2  # true - different salts
        """
        return self.pwd_context.hash(password)
    
    def verify_password(self, password: str, password_hash: str) -> bool:
        """
        checks if a password matches a hash.

        this is resistant to timing attacks thanks to bcrypt.

        args:
            password: plain text password to check
            password_hash: stored bcrypt hash

        returns:
            bool: true if the password is correct, false otherwise

        example:
            >>> hasher = passwordhasher()
            >>> hash_val = hasher.hash_password("securepass123")
            >>> hasher.verify_password("securepass123", hash_val)  # true
            >>> hasher.verify_password("wrongpassword", hash_val)  # false
        """
        return self.pwd_context.verify(password, password_hash)


# singleton instance to use across the app
# usage: from app.core.security.password import password_hasher
password_hasher = PasswordHasher()
