"""User business logic layer implementation."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationException
from app.core.security import hash_password, verify_password
from app.modules.users.models import User, UserRole, VerificationToken
from app.modules.users.schemas import SignUpRequest, UserUpdate


class UserService:
    """
    Service executing User domain logic (CRUD, Verification, and Authentication).
    """

    @staticmethod
    async def create_user(db: AsyncSession, data: SignUpRequest) -> User:
        """
        Registers an unverified user account, generating an email confirmation token.
        """
        # Validate unique email constraint
        existing_email = await UserService.get_user_by_email(db, data.email)
        if existing_email:
            raise ValidationException("Account with this email already exists.")

        # Validate unique username constraint
        existing_username = await UserService.get_user_by_username(db, data.username)
        if existing_username:
            raise ValidationException("Username is already taken.")

        # Hash credentials securely
        hashed_pw = hash_password(data.password)

        new_user = User(
            email=data.email,
            username=data.username,
            full_name=data.full_name,
            password_hash=hashed_pw,
            is_verified=False,
            role=UserRole.USER
        )

        db.add(new_user)
        await db.flush()  # Populates new_user.id

        # Generate a secure 32-byte hexadecimal token
        token_str = secrets.token_urlsafe(32)
        expiry = datetime.now(timezone.utc) + timedelta(hours=24)

        token_record = VerificationToken(
            user_id=new_user.id,
            token=token_str,
            expires_at=expiry
        )
        db.add(token_record)
        await db.flush()

        # SIMULATED SENDING (Print details to stdout for mock SMTP testing)
        # ── Verification Mocks ─────────────────────────────────────────────
        verify_url = f"http://localhost:8000/auth/verify-email?token={token_str}"
        print(f"\n[DEV MOCK EMAIL] Verification link for user {new_user.username}: {verify_url}\n")
        # ──────────────────────────────────────────────────────────────────

        return new_user

    @staticmethod
    async def authenticate_user(
        db: AsyncSession, username_or_email: str, password: str
    ) -> User:
        """
        Authenticates credentials against username/email.
        """
        query = select(User).where(
            or_(User.email == username_or_email, User.username == username_or_email)
        )
        result = await db.execute(query)
        user = result.scalar_one_or_none()

        if not user:
            raise ValidationException("Invalid username, email or password.")

        if not verify_password(password, user.password_hash):
            raise ValidationException("Invalid username, email or password.")

        return user

    @staticmethod
    async def verify_email_token(db: AsyncSession, token: str) -> None:
        """
        Confirms a token value and flags the user is_verified = True.
        """
        query = select(VerificationToken).where(VerificationToken.token == token)
        result = await db.execute(query)
        token_record = result.scalar_one_or_none()

        if not token_record:
            raise ValidationException("Invalid or expired verification token.")

        # Check expiration date
        if token_record.expires_at < datetime.now(timezone.utc):
            # Clean up the expired token
            await db.delete(token_record)
            await db.commit()
            raise ValidationException("Verification token has expired. Please request a new one.")

        # Flag user as verified
        user_query = select(User).where(User.id == token_record.user_id)
        user_result = await db.execute(user_query)
        user = user_result.scalar_one()

        user.is_verified = True

        # Delete token after use
        await db.delete(token_record)
        await db.commit()

    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
        """
        Retrieves user details by email index.
        """
        query = select(User).where(User.email == email)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_by_username(db: AsyncSession, username: str) -> Optional[User]:
        """
        Retrieves user details by username index.
        """
        query = select(User).where(User.username == username)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id) -> Optional[User]:
        """
        Retrieves user details by primary key UUID.
        """
        query = select(User).where(User.id == user_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def update_profile(db: AsyncSession, user: User, data: UserUpdate) -> User:
        """
        Updates basic profile info with username unique checks.
        """
        if data.username is not None and data.username != user.username:
            # Check username unique conflict
            conflict = await UserService.get_user_by_username(db, data.username)
            if conflict:
                raise ValidationException("Username is already taken.")
            user.username = data.username

        if data.full_name is not None:
            user.full_name = data.full_name

        user.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(user)
        return user
