"""
Auth endpoint tests — register, login, MFA setup, password change.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import create_user


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "new@example.com",
            "password": "NewPass@1",
            "full_name": "New User",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "new@example.com"
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, db_session: AsyncSession) -> None:
    await create_user(db_session, email="dup@example.com")
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "Test@1234"},
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "password": "password"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, db_session: AsyncSession) -> None:
    await create_user(db_session, email="login@example.com", password="Test@1234")
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "Test@1234"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, db_session: AsyncSession) -> None:
    await create_user(db_session, email="badpw@example.com", password="Test@1234")
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "badpw@example.com", "password": "Wrong@999"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_requires_auth(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_authenticated(client: AsyncClient, db_session: AsyncSession) -> None:
    await create_user(db_session, email="profile@example.com", password="Test@1234")
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "profile@example.com", "password": "Test@1234"},
    )
    token = login.json()["access_token"]

    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["email"] == "profile@example.com"
