"""
Fraud prediction endpoint tests — score, model info.
"""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.user import User
from tests.conftest import create_account, create_user


async def _login(client: AsyncClient, email: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Test@1234"},
    )
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_fraud_score_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_account: Account,
) -> None:
    token = await _login(client, test_user.email)

    resp = await client.post(
        "/api/v1/fraud/score",
        json={
            "account_id": str(test_account.id),
            "amount": 500.0,
            "currency": "USD",
            "merchant_name": "Unknown Vendor",
            "channel": "online",
            "transaction_at": datetime.now(UTC).isoformat(),
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert 0.0 <= body["fraud_score"] <= 1.0
    assert body["risk_level"] in ("low", "medium", "high", "critical")
    assert body["recommended_action"] in ("allow", "review", "block")
    assert "top_features" in body
    assert "model_version" in body


@pytest.mark.asyncio
async def test_fraud_score_unknown_account(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
) -> None:
    import uuid

    token = await _login(client, test_user.email)
    resp = await client.post(
        "/api/v1/fraud/score",
        json={
            "account_id": str(uuid.uuid4()),
            "amount": 100.0,
            "channel": "pos",
            "transaction_at": datetime.now(UTC).isoformat(),
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_model_info(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
) -> None:
    token = await _login(client, test_user.email)
    resp = await client.get(
        "/api/v1/fraud/model/info",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "model_version" in body
    assert "feature_columns" in body
    assert len(body["feature_columns"]) == 29
    assert "thresholds" in body


@pytest.mark.asyncio
async def test_batch_score_requires_admin(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
) -> None:
    token = await _login(client, test_user.email)
    resp = await client.post(
        "/api/v1/fraud/score/batch",
        json={"transaction_ids": []},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
