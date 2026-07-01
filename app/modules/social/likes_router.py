"""Likes endpoints router."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.social.service import SocialService
from app.modules.users.dependencies import get_current_user
from app.modules.users.models import User

router = APIRouter(prefix="/posts", tags=["Likes"])


@router.post(
    "/{id}/like",
    status_code=status.HTTP_201_CREATED,
    summary="Like a post",
    description="Likes a post. Users cannot like their own posts, and cannot like the same post twice. Accessible by unverified users."
)
async def like_post(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Saves a post like verifying self-liking and duplicate rules.
    """
    await SocialService.add_like(db, current_user.id, id)
    return {"detail": "Post liked successfully."}


@router.delete(
    "/{id}/like",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Unlike a post",
    description="Removes a previously placed like from a post. Accessible by unverified users."
)
async def unlike_post(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Removes the post like.
    """
    await SocialService.remove_like(db, current_user.id, id)
    return None
