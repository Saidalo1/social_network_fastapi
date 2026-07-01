"""Social networking business logic layer (Posts, Comments, Likes, and Feed)."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.modules.social.models import Comment, Like, Post
from app.modules.social.schemas import (
    AuthorGroupResponse,
    CommentCreate,
    FeedPostResponse,
    PostCreate,
    PostUpdate,
)


class SocialService:
    """
    Service executing Social domain logic (Posts, Comments, Likes, Feed).
    """

    @staticmethod
    async def create_post(db: AsyncSession, author_id: uuid.UUID, data: PostCreate) -> Post:
        """
        Creates and stores a new social network publication.
        """
        new_post = Post(
            author_id=author_id,
            title=data.title,
            content=data.content
        )
        db.add(new_post)
        await db.commit()
        await db.refresh(new_post)
        return new_post

    @staticmethod
    async def get_post_by_id(db: AsyncSession, post_id: uuid.UUID) -> Post:
        """
        Retrieves a post. Raises 404 NotFoundException if not present.
        """
        query = select(Post).where(Post.id == post_id)
        result = await db.execute(query)
        post = result.scalar_one_or_none()
        if not post:
            raise NotFoundException("Post not found.")
        return post

    @staticmethod
    async def get_post_detail(db: AsyncSession, post_id: uuid.UUID) -> Post:
        """
        Retrieves a post with eager loaded comments. Raises 404 if missing.
        """
        query = select(Post).where(Post.id == post_id).options(
            selectinload(Post.comments)
        )
        result = await db.execute(query)
        post = result.scalar_one_or_none()
        if not post:
            raise NotFoundException("Post not found.")
        return post

    @staticmethod
    async def update_post(
        db: AsyncSession, user_id: uuid.UUID, post_id: uuid.UUID, data: PostUpdate
    ) -> Post:
        """
        Updates post fields. Restricts operations to the original author only.
        """
        post = await SocialService.get_post_by_id(db, post_id)

        # Enforce author-only permissions
        if post.author_id != user_id:
            raise ForbiddenException("You do not have permission to modify this post.")

        if data.title is not None:
            post.title = data.title
        if data.content is not None:
            post.content = data.content

        post.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(post)
        return post

    @staticmethod
    async def delete_post(db: AsyncSession, user_id: uuid.UUID, post_id: uuid.UUID) -> None:
        """
        Removes a post. Restricts operation to the original author only.
        """
        post = await SocialService.get_post_by_id(db, post_id)

        # Enforce author-only permissions
        if post.author_id != user_id:
            raise ForbiddenException("You do not have permission to delete this post.")

        await db.delete(post)
        await db.commit()

    @staticmethod
    async def create_comment(
        db: AsyncSession, author_id: uuid.UUID, post_id: uuid.UUID, data: CommentCreate
    ) -> Comment:
        """
        Adds a comment to an existing post.
        """
        # Verify target post exists
        await SocialService.get_post_by_id(db, post_id)

        new_comment = Comment(
            post_id=post_id,
            author_id=author_id,
            content=data.content
        )
        db.add(new_comment)
        await db.commit()
        await db.refresh(new_comment)
        return new_comment

    @staticmethod
    async def delete_comment(
        db: AsyncSession, user_id: uuid.UUID, post_id: uuid.UUID, comment_id: uuid.UUID
    ) -> None:
        """
        Deletes a comment. Restricts operation to the comment author only.
        """
        query = select(Comment).where(Comment.id == comment_id)
        result = await db.execute(query)
        comment = result.scalar_one_or_none()

        if not comment:
            raise NotFoundException("Comment not found.")

        if comment.post_id != post_id:
            raise ValidationException("Comment does not belong to the specified post.")

        # Enforce author-only permission
        if comment.author_id != user_id:
            raise ForbiddenException("You do not have permission to delete this comment.")

        await db.delete(comment)
        await db.commit()

    @staticmethod
    async def add_like(db: AsyncSession, user_id: uuid.UUID, post_id: uuid.UUID) -> Like:
        """
        Places a like on a post. Enforces self-liking and duplicate check constraints.
        """
        post = await SocialService.get_post_by_id(db, post_id)

        # 1. User cannot like their own post
        if post.author_id == user_id:
            raise ValidationException("You cannot like your own post.")

        # 2. Check duplicate like to prevent database constraint exceptions
        like_query = select(Like).where(
            and_(Like.user_id == user_id, Like.post_id == post_id)
        )
        like_result = await db.execute(like_query)
        existing_like = like_result.scalar_one_or_none()
        if existing_like:
            raise ValidationException("You have already liked this post.")

        new_like = Like(
            user_id=user_id,
            post_id=post_id
        )
        db.add(new_like)
        await db.commit()
        await db.refresh(new_like)
        return new_like

    @staticmethod
    async def remove_like(db: AsyncSession, user_id: uuid.UUID, post_id: uuid.UUID) -> None:
        """
        Removes a like from a post.
        """
        # Verify target post exists
        await SocialService.get_post_by_id(db, post_id)

        like_query = select(Like).where(
            and_(Like.user_id == user_id, Like.post_id == post_id)
        )
        like_result = await db.execute(like_query)
        like = like_result.scalar_one_or_none()

        if not like:
            raise NotFoundException("Like not found.")

        await db.delete(like)
        await db.commit()

    @staticmethod
    async def get_feed(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 10,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> List[AuthorGroupResponse]:
        """
        Retrieves a feed page of posts, filtered and grouped by author username.

        Pagination applies directly to the underlying posts limit/offset.
        """
        # Base query to fetch posts, loading authors and likes eagerly
        query = select(Post).options(
            selectinload(Post.author),
            selectinload(Post.likes)
        )

        filters = []
        if search:
            filters.append(
                or_(
                    Post.title.ilike(f"%{search}%"),
                    Post.content.ilike(f"%{search}%")
                )
            )
        if date_from:
            filters.append(Post.created_at >= date_from)
        if date_to:
            filters.append(Post.created_at <= date_to)

        if filters:
            query = query.where(and_(*filters))

        # Order by newest first
        query = query.order_by(Post.created_at.desc()).offset(skip).limit(limit)

        result = await db.execute(query)
        posts = result.scalars().all()

        # Group posts by author's username while keeping the feed sorting order
        grouped = []
        author_map = {}  # maps username -> index in grouped list

        for post in posts:
            username = post.author.username

            # Format post likes as flat UUID lists
            liking_user_uuids = [like.user_id for like in post.likes]
            feed_post = FeedPostResponse(
                id=post.id,
                title=post.title,
                content=post.content,
                likes=liking_user_uuids
            )

            if username in author_map:
                idx = author_map[username]
                grouped[idx].posts.append(feed_post)
            else:
                author_group = AuthorGroupResponse(
                    username=username,
                    posts=[feed_post]
                )
                grouped.append(author_group)
                author_map[username] = len(grouped) - 1

        return grouped

    @staticmethod
    async def get_posts_flat(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 10,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> List[Post]:
        """
        Retrieves a flat list of posts (supporting pagination and filters).
        """
        query = select(Post)
        filters = []
        if search:
            filters.append(
                or_(
                    Post.title.ilike(f"%{search}%"),
                    Post.content.ilike(f"%{search}%")
                )
            )
        if date_from:
            filters.append(Post.created_at >= date_from)
        if date_to:
            filters.append(Post.created_at <= date_to)

        if filters:
            query = query.where(and_(*filters))

        query = query.order_by(Post.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all())
