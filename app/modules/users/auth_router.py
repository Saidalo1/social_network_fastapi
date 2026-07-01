"""Authentication routing endpoints definitions (Signup, Login, Verification, and Token Refresh)."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AuthenticationException
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.modules.users.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.users.schemas import (
    LoginRequest,
    SignUpRequest,
    TokenRefreshRequest,
    TokenResponse,
    UserResponse,
)
from app.modules.users.service import UserService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description="Validates unique email and username, hashes password, and creates an unverified account."
)
async def register(
    data: SignUpRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Saves a new user to the database and schedules email verification.
    """
    user = await UserService.create_user(db, data)
    await db.commit()
    await db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate credentials and generate JWT tokens",
    description="Accepts username or email, verifies credentials, and returns bearer tokens. Works for unverified users."
)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Verifies user credentials and issues JWT Access & Refresh tokens.
    """
    user = await UserService.authenticate_user(db, data.username_or_email, data.password)

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token
    )


@router.get(
    "/verify-email",
    summary="Confirm email verification token",
    description="Checks the verification UUID token sent to email and sets the user status to is_verified = True."
)
async def verify_email(
    token: str = Query(..., description="Unique verification token"),
    db: AsyncSession = Depends(get_db)
):
    """
    Verifies the email confirmation token.
    """
    await UserService.verify_email_token(db, token)
    return {"detail": "Email verified successfully. You can now create posts and comments."}


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Obtain a new access token",
    description="Takes a valid refresh token and returns a new access token with a renewed expiry."
)
async def refresh(
    data: TokenRefreshRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Decodes the refresh token and generates a new token pair.
    """
    payload = decode_token(data.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise AuthenticationException("Invalid or expired refresh token.")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise AuthenticationException("Invalid refresh token payload.")

    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise AuthenticationException("Invalid identity pattern.")

    user = await UserService.get_user_by_id(db, user_uuid)
    if not user:
        raise AuthenticationException("User account not found.")

    new_access = create_access_token(user.id)
    new_refresh = create_refresh_token(user.id)

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Retrieve current user details",
    description="Returns detailed profile information for the authenticated bearer token user."
)
async def get_me(
    current_user: User = Depends(get_current_user)
):
    """
    Fetches the authenticated profile metadata.
    """
    return current_user
