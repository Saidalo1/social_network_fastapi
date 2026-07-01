"""Authentication and cryptographic security functions (argon2id and JWT)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from jwt.exceptions import PyJWTError

from app.core.config import settings

# Initialize Argon2id password hasher (OWASP recommended parameters are built-in)
ph = PasswordHasher()


def hash_password(password: str) -> str:
    """
    Hashes a raw password using the Argon2id memory-hard algorithm.
    """
    return ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plain password against an Argon2id hash.
    """
    try:
        return ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, ValueError, TypeError):
        return False


def create_token(data: Dict[str, Any], expires_delta: timedelta) -> str:
    """
    Helper function to encode a signed JWT payload.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_access_token(subject: str) -> str:
    """
    Creates a JWT access token for authenticating API requests.
    """
    expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return create_token({"sub": str(subject), "type": "access"}, expires)


def create_refresh_token(subject: str) -> str:
    """
    Creates a long-lived JWT refresh token for obtaining new access tokens.
    """
    expires = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return create_token({"sub": str(subject), "type": "refresh"}, expires)


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decodes and validates a JWT token. Returns payload if valid, otherwise None.
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except PyJWTError:
        return None
