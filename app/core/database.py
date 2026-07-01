"""SQLAlchemy async database setup and session injection dependency."""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# Setup database async engine with connection pooling options
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # Set to True to log raw SQL statements in development
    pool_pre_ping=True,  # Heartbeat connection check to drop stale connections
    future=True,
)

# Async session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """
    Declarative base class for all application database models.
    """
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency yielding an active database session for a single request.

    Session is automatically closed upon request completion.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
