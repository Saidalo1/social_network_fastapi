"""Integration tests for authentication endpoints (registration, verification, login)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User

pytestmark = pytest.mark.asyncio


async def test_successful_auth_flow(client: AsyncClient, db_session: AsyncSession):
    """
    Validates complete signup, token generation, email verification, and profile login.
    """
    signup_payload = {
        "email": "testuser@gmail.com",
        "username": "test_username",
        "full_name": "Test User Name",
        "password": "securepassword123"
    }

    # 1. Sign Up
    response = await client.post("/auth/register", json=signup_payload)
    assert response.status_code == 201
    user_data = response.json()
    assert user_data["email"] == signup_payload["email"]
    assert user_data["username"] == signup_payload["username"]
    assert user_data["is_verified"] is False

    # Fetch token from database directly
    query = select(User).where(User.email == signup_payload["email"])
    result = await db_session.execute(query)
    user = result.scalar_one()

    # Verify token exists
    await db_session.refresh(user, ["verification_token"])
    assert user.verification_token is not None
    token_str = user.verification_token.token

    # 2. Try accessing secure /me (should work but show is_verified=False)
    # Get tokens first via login ( ТЗ states unverified users can login)
    login_payload = {
        "username_or_email": signup_payload["username"],
        "password": signup_payload["password"]
    }
    response = await client.post("/auth/login", json=login_payload)
    assert response.status_code == 200
    tokens = response.json()
    assert "access_token" in tokens

    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["is_verified"] is False

    # 3. Confirm verification token
    response = await client.get(f"/auth/verify-email?token={token_str}")
    assert response.status_code == 200
    assert "verified successfully" in response.json()["detail"]

    # 4. Check status in DB is updated
    await db_session.refresh(user)
    assert user.is_verified is True


async def test_duplicate_registration_fails(client: AsyncClient):
    """
    Verifies unique email and username constraint checks.
    """
    signup_payload = {
        "email": "unique@gmail.com",
        "username": "unique_username",
        "full_name": "Unique Name",
        "password": "securepassword123"
    }

    # Register first time
    response = await client.post("/auth/register", json=signup_payload)
    assert response.status_code == 201

    # Register with duplicate email
    duplicate_email = signup_payload.copy()
    duplicate_email["username"] = "different_username"
    response = await client.post("/auth/register", json=duplicate_email)
    assert response.status_code == 400
    assert "email already exists" in response.json()["detail"].lower()

    # Register with duplicate username
    duplicate_username = signup_payload.copy()
    duplicate_username["email"] = "different_email@gmail.com"
    response = await client.post("/auth/register", json=duplicate_username)
    assert response.status_code == 400
    assert "username is already taken" in response.json()["detail"].lower()


async def test_login_validation(client: AsyncClient):
    """
    Verifies authentication with correct and incorrect credentials.
    """
    signup_payload = {
        "email": "login@gmail.com",
        "username": "login_user",
        "full_name": "Login User",
        "password": "password123"
    }
    await client.post("/auth/register", json=signup_payload)

    # Login with correct username
    response = await client.post("/auth/login", json={
        "username_or_email": "login_user",
        "password": "password123"
    })
    assert response.status_code == 200

    # Login with correct email
    response = await client.post("/auth/login", json={
        "username_or_email": "login@gmail.com",
        "password": "password123"
    })
    assert response.status_code == 200

    # Login with incorrect password
    response = await client.post("/auth/login", json={
        "username_or_email": "login_user",
        "password": "wrongpassword"
    })
    assert response.status_code == 400
    assert "invalid" in response.json()["detail"].lower()


async def test_protected_routes_unauthorized(client: AsyncClient):
    """
    Ensures missing or invalid tokens result in 401 Unauthorized status.
    """
    # Try /me without header
    response = await client.get("/auth/me")
    assert response.status_code == 401

    # Try /me with invalid header
    headers = {"Authorization": "Bearer invalidtokenvalue123"}
    response = await client.get("/auth/me", headers=headers)
    assert response.status_code == 401
