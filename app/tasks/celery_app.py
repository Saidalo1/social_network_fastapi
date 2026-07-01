"""Celery application and task scheduler configurations."""

from celery import Celery

from app.core.config import settings

# Initialize Celery app with Redis broker and results backend
celery_app = Celery(
    "social_network_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

# Apply configuration configurations
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
)

# Autodiscover tasks in the app/tasks directory
celery_app.autodiscover_tasks(["app.tasks"])

# Define periodic beat scheduler schedules
celery_app.conf.beat_schedule = {
    "cleanup-unverified-users-hourly": {
        "task": "app.tasks.cleanup.cleanup_unverified_users",
        "schedule": 3600.0,  # Run once every hour (3600 seconds)
    },
    "cleanup-expired-posts-daily": {
        "task": "app.tasks.cleanup.cleanup_expired_posts",
        "schedule": 86400.0,  # Run once every 24 hours (86400 seconds)
    },
}
