"""
Pytest fixtures for the FinGuard API test suite.

Provides:
  - An in-memory SQLite async session for fast unit tests
  - An async test client wired to the FastAPI app
  - Factory helpers for creating test users, accounts, and transactions
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.db.base import Base, get_db
from app.main import app
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User

# ── In-memory SQLite (fast, no Docker required) ───────────────────────────────
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

_test_engine = create_async_engine(TEST_DB_URL, echo=False)
_TestSessionLocal = async_sessionmaker(
    bind=_test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def create_tables():
    """Create all tables once per test session."""
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield a fresh DB session per test, rolled back afterwards."""
    async with _TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client with the test DB injected via dependency override."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# ── User factories ────────────────────────────────────────────────────────────

async def create_user(
    db: AsyncSession,
    email: str = "test@example.com",
    password: str = "Test@1234",
    role: str = "user",
) -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.flush()
    return user


async def create_account(
    db: AsyncSession,
    user: User,
    institution: str = "Test Bank",
) -> Account:
    from app.core.security import encrypt_field

    account = Account(
        user_id=user.id,
        institution=institution,
        account_number_encrypted=encrypt_field("4111111111111111"),
        account_type="checking",
        currency="USD",
    )
    db.add(account)
    await db.flush()
    return account


async def create_transaction(
    db: AsyncSession,
    account: Account,
    amount: float = 100.0,
    merchant_name: str = "Test Merchant",
    fraud_score: float | None = None,
) -> Transaction:
    tx = Transaction(
        account_id=account.id,
        amount=amount,
        currency="USD",
        merchant_name=merchant_name,
        channel="online",
        status="completed",
        transaction_at=datetime.now(UTC),
        fraud_score=fraud_score,
        is_flagged=fraud_score is not None and fraud_score >= 0.4,
    )
    db.add(tx)
    await db.flush()
    return tx


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    return await create_user(db_session)


@pytest_asyncio.fixture
async def analyst_user(db_session: AsyncSession) -> User:
    return await create_user(
        db_session, email="analyst@example.com", role="analyst"
    )


@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession) -> User:
    return await create_user(
        db_session, email="admin@example.com", role="admin"
    )


@pytest_asyncio.fixture
async def test_account(db_session: AsyncSession, test_user: User) -> Account:
    return await create_account(db_session, test_user)
