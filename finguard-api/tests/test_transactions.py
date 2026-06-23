"""
Transaction endpoint tests — create, list, filter, export, feedback.
"""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.user import User
from tests.conftest import create_account, create_transaction, create_user


async def _login(client: AsyncClient, email: str, password: str = "Test@1234") -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_create_transaction(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_account: Account,
) -> None:
    await _login(client, test_user.email)
    token = await _login(client, test_user.email)

    resp = await client.post(
        "/api/v1/transactions",
        json={
            "account_id": str(test_account.id),
            "amount": "250.00",
            "currency": "USD",
            "merchant_name": "Amazon",
            "channel": "online",
            "status": "completed",
            "transaction_at": datetime.now(UTC).isoformat(),
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["merchant_name"] == "Amazon"
    assert float(data["amount"]) == 250.0


@pytest.mark.asyncio
async def test_list_transactions_paginated(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_account: Account,
) -> None:
    for i in range(5):
        await create_transaction(db_session, test_account, amount=float(i + 1) * 10)

    token = await _login(client, test_user.email)
    resp = await client.get(
        "/api/v1/transactions",
        params={"page": 1, "page_size": 3},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) <= 3
    assert "meta" in body
    assert body["meta"]["page"] == 1


@pytest.mark.asyncio
async def test_transaction_summary(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_account: Account,
) -> None:
    await create_transaction(db_session, test_account, amount=100.0)
    await create_transaction(db_session, test_account, amount=200.0, fraud_score=0.8)

    token = await _login(client, test_user.email)
    resp = await client.get(
        "/api/v1/transactions/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["flagged_count"] >= 1


@pytest.mark.asyncio
async def test_export_csv(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_account: Account,
) -> None:
    await create_transaction(db_session, test_account)
    token = await _login(client, test_user.email)

    resp = await client.get(
        "/api/v1/transactions/export",
        params={"format": "csv"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")


@pytest.mark.asyncio
async def test_feedback_requires_analyst(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_account: Account,
) -> None:
    tx = await create_transaction(db_session, test_account)
    token = await _login(client, test_user.email)

    resp = await client.post(
        f"/api/v1/transactions/{tx.id}/feedback",
        json={"is_fraud": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    # Regular user should be forbidden
    assert resp.status_code == 403
