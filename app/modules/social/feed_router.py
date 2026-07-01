"""Feed endpoint router."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.social.schemas import AuthorGroupResponse
from app.modules.social.service import SocialService

router = APIRouter(tags=["Feed"])


@router.get(
    "/feed",
    response_model=List[AuthorGroupResponse],
    summary="Get author-grouped posts feed",
    description="Returns the posts feed grouped by author username. Supports pagination, keyword search, and created_at date filtering. Accessible by everyone."
)
async def get_feed(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search term matching post title or content"),
    date_from: Optional[datetime] = Query(None, description="ISO format start date"),
    date_to: Optional[datetime] = Query(None, description="ISO format end date"),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieves the feed structured as user-grouped posts list.
    """
    feed = await SocialService.get_feed(
        db, skip=skip, limit=limit, search=search, date_from=date_from, date_to=date_to
    )
    return feed
