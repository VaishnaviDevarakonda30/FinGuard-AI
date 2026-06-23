"""
Analytics router — /api/v1/analytics/*

Provides aggregated time-series data for the frontend charts.
These are the endpoints that replace synthetic/random data in the UI.
"""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Query
from sqlalchemy import func, select, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from fastapi import Depends
from pydantic import BaseModel

from app.core.dependencies import CurrentUser
from app.db.base import get_db
from app.models.account import Account
from app.models.transaction import Transaction

router = APIRouter(prefix="/analytics", tags=["Analytics"])

DB = Annotated[AsyncSession, Depends(get_db)]


class TrendPoint(BaseModel):
    date: str
    transactions: int
    flagged: int
    avg_score: float | None


class TrendsResponse(BaseModel):
    points: list[TrendPoint]
    days: int


@router.get(
    "/trends",
    response_model=TrendsResponse,
    summary="Daily transaction trend for chart rendering",
)
async def get_trends(
    current_user: CurrentUser,
    db: DB,
    days: int = Query(30, ge=7, le=90, description="Number of days to look back"),
    account_id: str | None = Query(None),
) -> TrendsResponse:
    """
    Returns real per-day aggregates: total transactions, flagged count,
    and average fraud score. Used by Dashboard and Analytics charts.
    """
    since = datetime.now(UTC) - timedelta(days=days)

    query = (
        select(
            cast(Transaction.transaction_at, Date).label("day"),
            func.count(Transaction.id).label("total"),
            func.count(Transaction.id).filter(Transaction.is_flagged.is_(True)).label("flagged"),
            func.avg(Transaction.fraud_score).label("avg_score"),
        )
        .join(Account, Transaction.account_id == Account.id)
        .where(Transaction.transaction_at >= since)
    )

    # Scope to current user's accounts unless admin/analyst
    if current_user.role not in ("admin", "analyst"):
        query = query.where(Account.user_id == current_user.id)

    if account_id:
        query = query.where(Transaction.account_id == account_id)  # type: ignore[arg-type]

    query = query.group_by(cast(Transaction.transaction_at, Date)).order_by(
        cast(Transaction.transaction_at, Date)
    )

    result = await db.execute(query)
    rows = result.all()

    points = [
        TrendPoint(
            date=str(row.day),
            transactions=row.total,
            flagged=row.flagged,
            avg_score=round(float(row.avg_score), 4) if row.avg_score else None,
        )
        for row in rows
    ]

    return TrendsResponse(points=points, days=days)
