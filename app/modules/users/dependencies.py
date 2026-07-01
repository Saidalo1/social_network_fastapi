"""FastAPI route dependencies for authentication and permission checks."""

import uuid
from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AuthenticationException, ForbiddenException
from app.core.security import decode_token
from app.modules.users.models import User
from app.modules.users.service import UserService

# Define HTTP Bearer auth scheme
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    """
    Dependency returning the currently authenticated User.

    Raises 401 AuthenticationException if token is missing, invalid or expired.
    """
    if not credentials:
        raise AuthenticationException("Authorization header is missing or empty.")

    token = credentials.credentials
    payload = decode_token(token)
    if not payload:
        raise AuthenticationException("Invalid, expired or malformed signature token.")

    # Validate correct token type context
    token_type = payload.get("type")
    if token_type != "access":
        raise AuthenticationException("Incorrect token context scope, access token required.")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise AuthenticationException("Invalid token payload credentials.")

    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise AuthenticationException("Invalid user identity structure.")

    user = await UserService.get_user_by_id(db, user_uuid)
    if not user:
        raise AuthenticationException("Account no longer exists in system.")

    return user


async def require_verified_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Permission dependency restricting access to email-verified users only.

    Raises 403 ForbiddenException if user has not completed verification.
    """
    if not current_user.is_verified:
        raise ForbiddenException("Access denied. Please verify your email first.")
    return current_user
