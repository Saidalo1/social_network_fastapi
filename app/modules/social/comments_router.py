"""Comments endpoints router."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.social.schemas import CommentCreate, CommentResponse
from app.modules.social.service import SocialService
from app.modules.users.dependencies import require_verified_user
from app.modules.users.models import User

router = APIRouter(prefix="/posts", tags=["Comments"])


@router.post(
    "/{id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a comment to a post",
    description="Creates a new comment on a specific post. Accessible by verified users only."
)
async def create_comment(
    id: uuid.UUID,
    data: CommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_verified_user)
):
    """
    Saves a comment linked to the post.
    """
    comment = await SocialService.create_comment(db, current_user.id, id, data)
    return comment


@router.delete(
    "/{post_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a comment",
    description="Deletes a specific comment by ID. Restricts deletion to the comment's author (who must be verified)."
)
async def delete_comment(
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_verified_user)
):
    """
    Removes the comment after checking author permissions.
    """
    await SocialService.delete_comment(db, current_user.id, post_id, comment_id)
    return None
