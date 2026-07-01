"""Integration tests for social endpoints (Posts, Comments, Likes, Feed)."""

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User

pytestmark = pytest.mark.asyncio


async def _create_verified_user(client: AsyncClient, db_session: AsyncSession, email: str, username: str) -> dict:
    """Helper to create a fully verified user and return their tokens and model."""
    signup_payload = {
        "email": email,
        "username": username,
        "full_name": "Test User",
        "password": "securepassword123"
    }
    await client.post("/auth/register", json=signup_payload)

    # Get user and verify
    query = select(User).where(User.email == email)
    result = await db_session.execute(query)
    user = result.scalar_one()
    user.is_verified = True
    await db_session.commit()

    # Log in
    login_res = await client.post("/auth/login", json={
        "username_or_email": username,
        "password": "securepassword123"
    })
    return {"user": user, "tokens": login_res.json(), "headers": {"Authorization": f"Bearer {login_res.json()['access_token']}"}}


async def _create_unverified_user(client: AsyncClient, username: str) -> dict:
    """Helper to create an unverified user and return their login headers."""
    signup_payload = {
        "email": f"{username}@gmail.com",
        "username": username,
        "full_name": "Unverified User",
        "password": "securepassword123"
    }
    await client.post("/auth/register", json=signup_payload)
    login_res = await client.post("/auth/login", json={
        "username_or_email": username,
        "password": "securepassword123"
    })
    return {"headers": {"Authorization": f"Bearer {login_res.json()['access_token']}"}}


async def test_access_rules_for_unverified_users(client: AsyncClient, db_session: AsyncSession):
    """
    Verifies that unverified users CANNOT write posts/comments, but CAN like posts.
    """
    verified = await _create_verified_user(client, db_session, "verified@gmail.com", "verified_user")
    unverified = await _create_unverified_user(client, "unverified_user")

    # 1. Verified user creates a post
    post_payload = {"title": "Verified Post Title", "content": "Verified post content description"}
    post_res = await client.post("/posts", json=post_payload, headers=verified["headers"])
    assert post_res.status_code == 201
    post_id = post_res.json()["id"]

    # 2. Unverified user attempts to create a post (should be 403 Forbidden)
    bad_post_res = await client.post("/posts", json={"title": "Bad Title", "content": "Bad Content"}, headers=unverified["headers"])
    assert bad_post_res.status_code == 403
    assert "verify your email" in bad_post_res.json()["detail"]

    # 3. Unverified user attempts to create a comment (should be 403 Forbidden)
    bad_comment_res = await client.post(f"/posts/{post_id}/comments", json={"content": "Unverified comment"}, headers=unverified["headers"])
    assert bad_comment_res.status_code == 403

    # 4. Unverified user likes the post (should succeed!)
    like_res = await client.post(f"/posts/{post_id}/like", headers=unverified["headers"])
    assert like_res.status_code == 201
    assert "liked successfully" in like_res.json()["detail"]


async def test_post_crud_and_permissions(client: AsyncClient, db_session: AsyncSession):
    """
    Verifies post creation, modification, deletion, and author enforcement check.
    """
    user_a = await _create_verified_user(client, db_session, "usera@gmail.com", "user_a")
    user_b = await _create_verified_user(client, db_session, "userb@gmail.com", "user_b")

    # User A creates post
    post_payload = {"title": "Original Post Title", "content": "Original content of post A"}
    res = await client.post("/posts", json=post_payload, headers=user_a["headers"])
    assert res.status_code == 201
    post_id = res.json()["id"]

    # User B attempts to edit A's post (should fail with 403)
    edit_payload = {"title": "Hacked Title", "content": "Hacked Content"}
    res = await client.patch(f"/posts/{post_id}", json=edit_payload, headers=user_b["headers"])
    assert res.status_code == 403

    # User B attempts to delete A's post (should fail with 403)
    res = await client.delete(f"/posts/{post_id}", headers=user_b["headers"])
    assert res.status_code == 403

    # User A edits own post
    res = await client.patch(f"/posts/{post_id}", json={"title": "Updated Title"}, headers=user_a["headers"])
    assert res.status_code == 200
    assert res.json()["title"] == "Updated Title"

    # User A deletes own post
    res = await client.delete(f"/posts/{post_id}", headers=user_a["headers"])
    assert res.status_code == 204


async def test_comments_flow(client: AsyncClient, db_session: AsyncSession):
    """
    Verifies comment creation and author-only deletion rules.
    """
    user_a = await _create_verified_user(client, db_session, "comment_usera@gmail.com", "c_user_a")
    user_b = await _create_verified_user(client, db_session, "comment_userb@gmail.com", "c_user_b")

    # Create post
    post_res = await client.post("/posts", json={"title": "Comment Post", "content": "Content"}, headers=user_a["headers"])
    post_id = post_res.json()["id"]

    # User B adds a comment
    comment_payload = {"content": "This is a comment by B"}
    comment_res = await client.post(f"/posts/{post_id}/comments", json=comment_payload, headers=user_b["headers"])
    assert comment_res.status_code == 201
    comment_id = comment_res.json()["id"]

    # User A attempts to delete B's comment (should fail 403)
    res = await client.delete(f"/posts/{post_id}/comments/{comment_id}", headers=user_a["headers"])
    assert res.status_code == 403

    # User B deletes own comment
    res = await client.delete(f"/posts/{post_id}/comments/{comment_id}", headers=user_b["headers"])
    assert res.status_code == 204


async def test_likes_constraints(client: AsyncClient, db_session: AsyncSession):
    """
    Verifies self-liking restriction and double-liking DB uniqueness constraint.
    """
    user_a = await _create_verified_user(client, db_session, "likes_a@gmail.com", "likes_a")
    user_b = await _create_verified_user(client, db_session, "likes_b@gmail.com", "likes_b")

    # User A creates post
    post_res = await client.post("/posts", json={"title": "Likes post", "content": "content"}, headers=user_a["headers"])
    post_id = post_res.json()["id"]

    # 1. User A likes own post (should fail 400)
    res = await client.post(f"/posts/{post_id}/like", headers=user_a["headers"])
    assert res.status_code == 400
    assert "own post" in res.json()["detail"]

    # 2. User B likes A's post (should succeed)
    res = await client.post(f"/posts/{post_id}/like", headers=user_b["headers"])
    assert res.status_code == 201

    # 3. User B likes A's post again (should fail 400)
    res = await client.post(f"/posts/{post_id}/like", headers=user_b["headers"])
    assert res.status_code == 400
    assert "already liked" in res.json()["detail"]

    # 4. User B unlikes post (should succeed)
    res = await client.delete(f"/posts/{post_id}/like", headers=user_b["headers"])
    assert res.status_code == 204


async def test_feed_filters_pagination_and_format(client: AsyncClient, db_session: AsyncSession):
    """
    Verifies /feed grouping structure, search querying, date filters, and page sizes.
    """
    user_a = await _create_verified_user(client, db_session, "feeda@gmail.com", "feed_a")
    user_b = await _create_verified_user(client, db_session, "feedb@gmail.com", "feed_b")

    # Create posts
    post_a1 = await client.post("/posts", json={"title": "Apple post", "content": "Eating apples is healthy"}, headers=user_a["headers"])
    await client.post("/posts", json={"title": "Banana post", "content": "Sweet yellow banana fruit"}, headers=user_a["headers"])
    await client.post("/posts", json={"title": "Orange post", "content": "Orange citrus juice"}, headers=user_b["headers"])

    post_a1_id = post_a1.json()["id"]

    # User B likes post_a1
    await client.post(f"/posts/{post_a1_id}/like", headers=user_b["headers"])

    # 1. Check default feed format
    res = await client.get("/feed")
    assert res.status_code == 200
    feed_data = res.json()

    # Structure validation: must be list of author grouped posts
    assert isinstance(feed_data, list)
    assert len(feed_data) >= 2 # at least user_a and user_b

    # Check details of user_a group
    user_a_group = next(g for g in feed_data if g["username"] == "feed_a")
    assert len(user_a_group["posts"]) == 2

    # Verify post likes contains User B's UUID
    post_a1_feed = next(p for p in user_a_group["posts"] if p["id"] == post_a1_id)
    assert str(user_b["user"].id) in post_a1_feed["likes"]

    # 2. Check search keyword filter (should match "Citrus" or "Orange")
    res = await client.get("/feed?search=citrus")
    feed_data = res.json()
    assert len(feed_data) == 1
    assert feed_data[0]["username"] == "feed_b"
    assert feed_data[0]["posts"][0]["title"] == "Orange post"

    # 3. Check Date filters
    today = datetime.now(timezone.utc)
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    # date_from=yesterday and date_to=tomorrow should return all posts
    res = await client.get("/feed", params={"date_from": yesterday.isoformat(), "date_to": tomorrow.isoformat()})
    assert len(res.json()) >= 2

    # date_to=yesterday should return no posts
    res = await client.get("/feed", params={"date_to": yesterday.isoformat()})
    assert len(res.json()) == 0

    # 4. Check pagination (limit 1 post should return exactly 1 author group with 1 post)
    res = await client.get("/feed?limit=1")
    feed_data = res.json()
    assert len(feed_data) == 1
    assert len(feed_data[0]["posts"]) == 1
