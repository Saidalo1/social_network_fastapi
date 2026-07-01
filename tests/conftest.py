"""Pytest configuration and global test fixtures."""

import asyncio
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app

# Replace database name in DATABASE_URL for isolation
TEST_DATABASE_URL = settings.DATABASE_URL.replace(
    f"/{settings.POSTGRES_DB}", f"/{settings.POSTGRES_DB}_test"
)

# Create test engine with NullPool to prevent connection caching across pytest event loops
test_engine = create_async_engine(
    TEST_DATABASE_URL,
    poolclass=NullPool,
    future=True
)


# Test session factory
TestingSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """
    Creates an instance of the default event loop for the test session scope.
    """
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_database():
    """
    Sets up the test database schema before running tests and drops it after.

    Creates the '_test' database dynamically if not exists by connecting to default postgres db.
    """
    # Connect to default template db to create test db
    default_url = settings.DATABASE_URL.replace(f"/{settings.POSTGRES_DB}", "/postgres")
    admin_engine = create_async_engine(default_url, isolation_level="AUTOCOMMIT")

    async with admin_engine.connect() as conn:
        # Check if test database exists
        query = f"SELECT 1 FROM pg_database WHERE datname='{settings.POSTGRES_DB}_test'"
        res = await conn.execute(sa_text(query))
        exists = res.scalar()

        if not exists:
            await conn.execute(sa_text(f"CREATE DATABASE {settings.POSTGRES_DB}_test"))

    await admin_engine.dispose()

    # Create tables
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    # Drop tables
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await test_engine.dispose()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Yields an isolated async session for database operations within a single test.

    Rolls back any changes committed during the test execution.
    """
    async with TestingSessionLocal() as session:
        yield session
        # Clean up database tables content between tests
        await session.rollback()
        # Truncate all tables to ensure clean slate
        async with test_engine.begin() as conn:
            for table in reversed(Base.metadata.sorted_tables):
                await conn.execute(sa_text(f"TRUNCATE TABLE {table.name} RESTART IDENTITY CASCADE"))


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    HTTPX async client yielding requests mapped directly to the FastAPI app.

    Overrides default 'get_db' dependency with the test database session.
    """
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Using modern httpx transport pattern
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()



