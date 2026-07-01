"""Configuration manager using pydantic-settings."""

import os

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings parsed from environment variables.

    Ensures correct service connectivity for Docker and local execution.
    """
    DEBUG: bool = True
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000

    # Database Configuration
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int = 5432

    # Redis & Celery Configuration
    REDIS_URL: str
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    # JWT Security Configuration
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Cleanup Intervals & TTL
    UNVERIFIED_USER_CLEANUP_HOURS: int = 24
    POST_TTL_DAYS: int = 30

    @model_validator(mode="after")
    def adjust_hosts_for_local_run(self) -> "Settings":
        """
        Adjust db and redis connection hosts if running locally outside docker container.
        """
        # Check if we are running in docker container
        if not os.path.exists("/.dockerenv") and os.environ.get("RUNNING_IN_DOCKER") != "true":
            if self.POSTGRES_HOST == "db":
                self.POSTGRES_HOST = "localhost"

            # Update Redis URLs if they refer to docker service names
            if "://redis:" in self.REDIS_URL:
                self.REDIS_URL = self.REDIS_URL.replace("://redis:", "://localhost:")
            if "://redis:" in self.CELERY_BROKER_URL:
                self.CELERY_BROKER_URL = self.CELERY_BROKER_URL.replace("://redis:", "://localhost:")
            if "://redis:" in self.CELERY_RESULT_BACKEND:
                self.CELERY_RESULT_BACKEND = self.CELERY_RESULT_BACKEND.replace("://redis:", "://localhost:")
        return self

    @property
    def DATABASE_URL(self) -> str:
        """
        Constructs the async database URL for SQLAlchemy asyncpg.
        """
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
