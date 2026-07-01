"""Celery background tasks for database cleanup (unverified users and expired posts)."""

import asyncio
from datetime import datetime, timedelta, timezone

from celery.utils.log import get_task_logger
from sqlalchemy import delete

from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.modules.social.models import Post
from app.modules.users.models import User
from app.tasks.celery_app import celery_app

logger = get_task_logger(__name__)


async def _async_cleanup_unverified_users() -> int:
    """
    Deletes users who haven't verified their accounts within the cleanup timeframe limit.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.UNVERIFIED_USER_CLEANUP_HOURS)

    async with AsyncSessionLocal() as session:
        try:
            # Select unverified users created before the cutoff
            statement = delete(User).where(
                User.is_verified.is_(False),
                User.created_at < cutoff
            )
            result = await session.execute(statement)
            await session.commit()
            return result.rowcount
        except Exception as e:
            await session.rollback()
            logger.error(f"Error during async unverified users cleanup: {e}")
            raise e


async def _async_cleanup_expired_posts() -> int:
    """
    Deletes posts older than the configured TTL days limit.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.POST_TTL_DAYS)

    async with AsyncSessionLocal() as session:
        try:
            statement = delete(Post).where(
                Post.created_at < cutoff
            )
            result = await session.execute(statement)
            await session.commit()
            return result.rowcount
        except Exception as e:
            await session.rollback()
            logger.error(f"Error during async expired posts cleanup: {e}")
            raise e


@celery_app.task
def cleanup_unverified_users() -> int:
    """
    Celery task wrapper to clean up unverified users periodically.

    Disposes the engine connection pool explicitly to prevent process connection leaks.
    """
    logger.info("Starting periodic cleanup check for unverified users...")
    try:
        deleted_count = asyncio.run(_async_cleanup_unverified_users())
        if deleted_count > 0:
            logger.info(f"Successfully cleaned up {deleted_count} unverified user accounts.")
        else:
            logger.info("No unverified users exceeded the expiration limit.")
        return deleted_count
    finally:
        # Correctly dispose the async engine pool in the Celery thread context
        asyncio.run(engine.dispose())


@celery_app.task
def cleanup_expired_posts() -> int:
    """
    Celery task wrapper to clean up posts exceeding their TTL limit.

    Disposes the engine connection pool explicitly to prevent process connection leaks.
    """
    logger.info("Starting periodic cleanup check for expired posts...")
    try:
        deleted_count = asyncio.run(_async_cleanup_expired_posts())
        if deleted_count > 0:
            logger.info(f"Successfully cleaned up {deleted_count} expired posts.")
        else:
            logger.info("No posts exceeded the TTL expiration limit.")
        return deleted_count
    finally:
        # Correctly dispose the async engine pool in the Celery thread context
        asyncio.run(engine.dispose())
