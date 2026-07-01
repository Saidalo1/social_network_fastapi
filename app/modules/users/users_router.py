"""Users management router (PATCH /users/me)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.users.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.users.schemas import UserResponse, UserUpdate
from app.modules.users.service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update current user profile info",
    description="Updates the full name and/or username of the authenticated user. Enforces unique constraints."
)
async def update_profile(
    data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Partially updates the profile fields of the currently logged in user.
    """
    updated_user = await UserService.update_profile(db, current_user, data)
    return updated_user
