"""Posts endpoints router."""

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.social.schemas import (
    PostCreate,
    PostDetailResponse,
    PostResponse,
    PostUpdate,
)
from app.modules.social.service import SocialService
from app.modules.users.dependencies import require_verified_user
from app.modules.users.models import User

router = APIRouter(prefix="/posts", tags=["Posts"])


@router.get(
    "",
    response_model=List[PostResponse],
    summary="Get flat list of posts",
    description="Returns a paginated list of all posts. Supports search by title/content and filtering by dates. Accessible by everyone."
)
async def list_posts(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search term matching title or content"),
    date_from: Optional[datetime] = Query(None, description="ISO format start date"),
    date_to: Optional[datetime] = Query(None, description="ISO format end date"),
    db: AsyncSession = Depends(get_db)
):
    """
    Lists all posts with pagination, search, and date parameters.
    """
    posts = await SocialService.get_posts_flat(
        db, skip=skip, limit=limit, search=search, date_from=date_from, date_to=date_to
    )
    return posts


@router.post(
    "",
    response_model=PostResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new post",
    description="Publishes a new post. Accessible by verified users only."
)
async def create_post(
    data: PostCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_verified_user)
):
    """
    Creates a new post owned by the verified user.
    """
    post = await SocialService.create_post(db, current_user.id, data)
    return post


@router.get(
    "/{id}",
    response_model=PostDetailResponse,
    summary="Get post details and comments",
    description="Retrieves a single post by ID including its comments list. Accessible by everyone."
)
async def get_post(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieves detailed post information.
    """
    post = await SocialService.get_post_detail(db, id)
    return post


@router.patch(
    "/{id}",
    response_model=PostResponse,
    summary="Update a post",
    description="Updates title and/or content. Restricts updates to the post's author (who must be verified)."
)
async def update_post(
    id: uuid.UUID,
    data: PostUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_verified_user)
):
    """
    Updates post fields verifying author ownership.
    """
    post = await SocialService.update_post(db, current_user.id, id, data)
    return post


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a post",
    description="Deletes a post by ID. Restricts deletion to the post's author (who must be verified)."
)
async def delete_post(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_verified_user)
):
    """
    Deletes the post verifying author ownership.
    """
    await SocialService.delete_post(db, current_user.id, id)
    return None
