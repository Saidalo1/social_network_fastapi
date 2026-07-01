"""User and verification token database models."""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UserRole(str, enum.Enum):
    """
    Available authorization roles.
    """
    USER = "user"
    ADMIN = "admin"


class User(Base):
    """
    User DB model containing account details, role status, and audit timestamps.
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )
    username: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
        nullable=False
    )
    full_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole),
        default=UserRole.USER,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relationships
    verification_token: Mapped["VerificationToken"] = relationship(
        "VerificationToken",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False
    )

    posts: Mapped[list["Post"]] = relationship(  # noqa: F821 (Post imported/processed by SQLAlchemy later)
        "Post",
        back_populates="author",
        cascade="all, delete-orphan"
    )

    comments: Mapped[list["Comment"]] = relationship(  # noqa: F821 (Comment processed later)
        "Comment",
        back_populates="author",
        cascade="all, delete-orphan"
    )

    likes: Mapped[list["Like"]] = relationship(  # noqa: F821
        "Like",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User {self.username} role={self.role}>"


class VerificationToken(Base):
    """
    Model storing registration email verification tokens.

    Tokens are short lived (24 hours) and mapped to a User.
    """
    __tablename__ = "verification_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False
    )
    token: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relationship
    user: Mapped[User] = relationship("User", back_populates="verification_token")

    def __repr__(self) -> str:
        return f"<VerificationToken for User={self.user_id}>"
