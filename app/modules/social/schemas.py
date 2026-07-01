"""Pydantic validation schemas for posts, comments, likes, and feed payloads."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

# ==========================================
# Post Schemas
# ==========================================

class PostCreate(BaseModel):
    """
    Schema for creating a new post.
    """
    title: str = Field(
        ...,
        min_length=5,
        max_length=255,
        description="Title of the post, 5 to 255 characters"
    )
    content: str = Field(
        ...,
        max_length=10000,
        description="Content text of the post, maximum 10,000 characters"
    )


class PostUpdate(BaseModel):
    """
    Schema for updating an existing post.
    """
    title: Optional[str] = Field(
        None,
        min_length=5,
        max_length=255
    )
    content: Optional[str] = Field(
        None,
        max_length=10000
    )


class PostResponse(BaseModel):
    """
    Schema representing basic post details.
    """
    id: uuid.UUID
    author_id: uuid.UUID
    title: str
    content: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# Comment Schemas
# ==========================================

class CommentCreate(BaseModel):
    """
    Schema for adding a comment to a post.
    """
    content: str = Field(
        ...,
        max_length=2000,
        description="Content of the comment, maximum 2,000 characters"
    )


class CommentResponse(BaseModel):
    """
    Schema representing a comment returned in API response.
    """
    id: uuid.UUID
    post_id: uuid.UUID
    author_id: uuid.UUID
    content: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# Detailed Post Response (Includes Comments)
# ==========================================

class PostDetailResponse(BaseModel):
    """
    Detailed response for a single post, including its comments.
    """
    id: uuid.UUID
    author_id: uuid.UUID
    title: str
    content: str
    created_at: datetime
    updated_at: datetime
    comments: List[CommentResponse] = []

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# Structured Feed Schemas (TЗ 1.5)
# ==========================================

class FeedPostResponse(BaseModel):
    """
    Post structure inside the feed list, containing list of liking user UUIDs.
    """
    id: uuid.UUID
    title: str
    content: str
    likes: List[uuid.UUID] = []


class AuthorGroupResponse(BaseModel):
    """
    Author grouped posts response matching feed requirements.
    """
    username: str
    posts: List[FeedPostResponse]
