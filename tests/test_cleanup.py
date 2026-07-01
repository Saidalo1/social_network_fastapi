"""Integration tests for background database cleanup tasks (Celery)."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.social.models import Post
from app.modules.users.models import User
from app.tasks.cleanup import (
    _async_cleanup_expired_posts,
    _async_cleanup_unverified_users,
)
from tests.conftest import TestingSessionLocal

pytestmark = pytest.mark.asyncio


async def test_cleanup_unverified_users_task(db_session: AsyncSession, monkeypatch):
    """
    Verifies that unverified accounts older than 24h are deleted.

    Verified accounts or recently created unverified accounts must remain.
    """
    monkeypatch.setattr("app.tasks.cleanup.AsyncSessionLocal", TestingSessionLocal)
    now = datetime.now(timezone.utc)

    # 1. Old unverified user (should be deleted)
    old_unverified = User(
        email="old_unverified@gmail.com",
        username="old_unverified",
        full_name="Old Unverified",
        password_hash="somehash",
        is_verified=False,
        created_at=now - timedelta(days=3)
    )

    # 2. Recent unverified user (should NOT be deleted)
    recent_unverified = User(
        email="recent_unverified@gmail.com",
        username="recent_unverified",
        full_name="Recent Unverified",
        password_hash="somehash",
        is_verified=False,
        created_at=now - timedelta(hours=2)
    )

    # 3. Old verified user (should NOT be deleted)
    old_verified = User(
        email="old_verified@gmail.com",
        username="old_verified",
        full_name="Old Verified",
        password_hash="somehash",
        is_verified=True,
        created_at=now - timedelta(days=3)
    )

    db_session.add_all([old_unverified, recent_unverified, old_verified])
    await db_session.commit()

    # Run the Celery cleanup task synchronously (which runs asyncio.run() on internal helper)
    # The task will run on a separate event loop inside asyncio.run, connecting to the test database
    # Wait, the task connects using settings.DATABASE_URL.
    # In tests, settings.DATABASE_URL is social_db. But conftest overrides DATABASE_URL?
    # Ah! conftest overrides TestingSessionLocal, but it does NOT override settings.DATABASE_URL
    # inside app.tasks.cleanup! So app.tasks.cleanup will connect to the active social_db, NOT the test db!
    # To fix this, we can temporarily override the Celery task target database, or run the internal helper
    # directly using the db_session, or override settings.DATABASE_URL during the test run!
    # Overriding settings.DATABASE_URL in the test is very clean:
    # settings.POSTGRES_DB = f"{settings.POSTGRES_DB}_test"
    # Let's do that! But wait, is settings.DATABASE_URL a dynamic property?
    # Yes, settings.DATABASE_URL is a property returning:
    # f"postgresql+asyncpg://.../{self.POSTGRES_DB}"
    # So if we change settings.POSTGRES_DB = f"{settings.POSTGRES_DB}_test" before running the task,
    # the Celery task will dynamically connect to the test database! That is extremely smart and clean!

    # Execute the internal async cleanup directly within the test event loop
    deleted_count = await _async_cleanup_unverified_users()
    assert deleted_count == 1

    # Verify results in the database
    # Old unverified should be gone
    res = await db_session.execute(select(User).where(User.username == "old_unverified"))
    assert res.scalar_one_or_none() is None

    # Recent unverified should remain
    res = await db_session.execute(select(User).where(User.username == "recent_unverified"))
    assert res.scalar_one_or_none() is not None

    # Old verified should remain
    res = await db_session.execute(select(User).where(User.username == "old_verified"))
    assert res.scalar_one_or_none() is not None


async def test_cleanup_expired_posts_task(db_session: AsyncSession, monkeypatch):
    """
    Verifies that posts older than 30 days are automatically cleaned up by Celery.
    """
    monkeypatch.setattr("app.tasks.cleanup.AsyncSessionLocal", TestingSessionLocal)
    now = datetime.now(timezone.utc)

    # Need a user to author the posts
    author = User(
        email="author@gmail.com",
        username="author_test",
        full_name="Author",
        password_hash="somehash",
        is_verified=True
    )
    db_session.add(author)
    await db_session.commit()

    # 1. Old post (should be deleted)
    old_post = Post(
        author_id=author.id,
        title="Old Post",
        content="Old Content",
        created_at=now - timedelta(days=40)
    )

    # 2. Recent post (should NOT be deleted)
    recent_post = Post(
        author_id=author.id,
        title="Recent Post",
        content="Recent Content",
        created_at=now - timedelta(days=1)
    )

    db_session.add_all([old_post, recent_post])
    await db_session.commit()

    # Execute the internal async cleanup directly within the test event loop
    deleted_count = await _async_cleanup_expired_posts()
    assert deleted_count == 1

    # Verify old post is gone
    res = await db_session.execute(select(Post).where(Post.title == "Old Post"))
    assert res.scalar_one_or_none() is None

    # Verify recent post remains
    res = await db_session.execute(select(Post).where(Post.title == "Recent Post"))
    assert res.scalar_one_or_none() is not None
