"""Pydantic schemas for User data validation and API payloads."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# Custom regex matching requirements:
# username: Latin letters, digits, and underscores only
USERNAME_PATTERN = r"^[a-zA-Z0-9_]+$"
# full_name: letters (Latin & Cyrillic), spaces, and hyphens only
FULL_NAME_PATTERN = r"^[a-zA-Zа-яА-ЯёЁ\s-]+$"


class SignUpRequest(BaseModel):
    """
    Schema for new user registration requests.
    """
    email: EmailStr = Field(
        ...,
        description="User email address"
    )
    username: str = Field(
        ...,
        min_length=3,
        max_length=32,
        pattern=USERNAME_PATTERN,
        description="Username, letters, digits, and underscores only"
    )
    full_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        pattern=FULL_NAME_PATTERN,
        description="Full display name, letters, spaces, and hyphens only"
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Password, minimum 8 characters"
    )


class LoginRequest(BaseModel):
    """
    Schema for user credentials authentication.
    """
    username_or_email: str = Field(
        ...,
        description="User unique email or username"
    )
    password: str = Field(
        ...,
        description="Cleartext password"
    )


class TokenResponse(BaseModel):
    """
    JWT Access and Refresh token output structure.
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefreshRequest(BaseModel):
    """
    Schema to renew an expired access token.
    """
    refresh_token: str


class UserResponse(BaseModel):
    """
    Standard serializable schema of user details returned in response payloads.
    """
    id: uuid.UUID
    email: str
    username: str
    full_name: str
    is_verified: bool
    role: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    """
    Payload schema to update profile fields.
    """
    username: Optional[str] = Field(
        None,
        min_length=3,
        max_length=32,
        pattern=USERNAME_PATTERN
    )
    full_name: Optional[str] = Field(
        None,
        min_length=2,
        max_length=100,
        pattern=FULL_NAME_PATTERN
    )
