"""
Transaction router — /api/v1/transactions/*

Endpoints:
  GET    /              list with filters + pagination
  POST   /              create a transaction
  GET    /summary       aggregate analytics
  GET    /export        CSV or PDF download
  GET    /{id}          single transaction detail
  PATCH  /{id}          partial update
  POST   /{id}/feedback analyst fraud label
  POST   /{id}/score    trigger on-demand ML scoring (calls fraud service)
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser, require_analyst_or_admin
from app.db.base import get_db
from app.schemas.transaction import (
    TransactionCreate,
    TransactionFeedback,
    TransactionFilters,
    TransactionListResponse,
    TransactionResponse,
    TransactionSummary,
    TransactionUpdate,
)
from app.services.transaction_service import TransactionService

router = APIRouter(prefix="/transactions", tags=["Transactions"])

DB = Annotated[AsyncSession, Depends(get_db)]


# ── List ──────────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=TransactionListResponse,
    summary="List transactions with filters and pagination",
)
async def list_transactions(
    current_user: CurrentUser,
    db: DB,
    # Filters forwarded as individual query params for OpenAPI clarity
    account_id: UUID | None = Query(None),
    status: str | None = Query(None),
    channel: str | None = Query(None),
    risk_level: str | None = Query(None),
    is_flagged: bool | None = Query(None),
    min_amount: float | None = Query(None, ge=0),
    max_amount: float | None = Query(None, ge=0),
    merchant_name: str | None = Query(None),
    date_from: str | None = Query(None, description="ISO 8601 datetime"),
    date_to: str | None = Query(None, description="ISO 8601 datetime"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("transaction_at"),
    sort_order: str = Query("desc"),
) -> TransactionListResponse:
    from datetime import datetime

    filters = TransactionFilters(
        account_id=account_id,
        status=status,
        channel=channel,
        risk_level=risk_level,
        is_flagged=is_flagged,
        min_amount=min_amount,
        max_amount=max_amount,
        merchant_name=merchant_name,
        date_from=datetime.fromisoformat(date_from) if date_from else None,
        date_to=datetime.fromisoformat(date_to) if date_to else None,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return await TransactionService(db).list_transactions(filters, current_user)


# ── Summary analytics ─────────────────────────────────────────────────────────

@router.get(
    "/summary",
    response_model=TransactionSummary,
    summary="Aggregate transaction analytics",
)
async def get_summary(
    current_user: CurrentUser,
    db: DB,
    account_id: UUID | None = Query(None),
) -> TransactionSummary:
    return await TransactionService(db).get_summary(account_id, current_user)


# ── Export ────────────────────────────────────────────────────────────────────

@router.get(
    "/export",
    summary="Export transactions as CSV or PDF",
    responses={
        200: {
            "content": {
                "text/csv": {},
                "application/pdf": {},
            }
        }
    },
)
async def export_transactions(
    current_user: CurrentUser,
    db: DB,
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    account_id: UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    is_flagged: bool | None = Query(None),
    risk_level: str | None = Query(None),
) -> Response:
    from datetime import datetime

    filters = TransactionFilters(
        account_id=account_id,
        date_from=datetime.fromisoformat(date_from) if date_from else None,
        date_to=datetime.fromisoformat(date_to) if date_to else None,
        is_flagged=is_flagged,
        risk_level=risk_level,
        page=1,
        page_size=10_000,
    )
    svc = TransactionService(db)
    if format == "pdf":
        content = await svc.export_pdf(filters, current_user)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=transactions.pdf"},
        )
    content = await svc.export_csv(filters, current_user)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=transactions.csv"},
    )


# ── Create ────────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new transaction",
)
async def create_transaction(
    payload: TransactionCreate,
    current_user: CurrentUser,
    db: DB,
) -> TransactionResponse:
    return await TransactionService(db).create(payload, current_user)


# ── Detail ────────────────────────────────────────────────────────────────────

@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Get a single transaction by ID",
)
async def get_transaction(
    transaction_id: UUID,
    current_user: CurrentUser,
    db: DB,
) -> TransactionResponse:
    return await TransactionService(db).get_by_id(transaction_id, current_user)


# ── Update ────────────────────────────────────────────────────────────────────

@router.patch(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Partially update a transaction",
)
async def update_transaction(
    transaction_id: UUID,
    payload: TransactionUpdate,
    current_user: CurrentUser,
    db: DB,
) -> TransactionResponse:
    return await TransactionService(db).update(transaction_id, payload, current_user)


# ── Analyst feedback ──────────────────────────────────────────────────────────

@router.post(
    "/{transaction_id}/feedback",
    response_model=TransactionResponse,
    summary="Submit fraud ground-truth label (analysts/admins only)",
    dependencies=[Depends(require_analyst_or_admin)],
)
async def submit_feedback(
    transaction_id: UUID,
    payload: TransactionFeedback,
    current_user: CurrentUser,
    db: DB,
) -> TransactionResponse:
    return await TransactionService(db).submit_feedback(
        transaction_id, payload.is_fraud, payload.notes, current_user
    )


# ── On-demand score ───────────────────────────────────────────────────────────

@router.post(
    "/{transaction_id}/score",
    response_model=TransactionResponse,
    summary="Trigger on-demand ML fraud scoring for a transaction",
)
async def score_transaction(
    transaction_id: UUID,
    current_user: CurrentUser,
    db: DB,
) -> TransactionResponse:
    """
    Fetches the transaction, runs ML scoring synchronously,
    and returns the updated transaction with fraud_score populated.
    Delegates to FraudService (imported here to avoid circular imports).
    """
    from app.services.fraud_service import FraudService

    tx_svc = TransactionService(db)
    fraud_svc = FraudService(db)

    tx = await tx_svc._get_transaction_or_404(transaction_id, current_user)
    updated = await fraud_svc.score_transaction(tx, current_user)
    return updated
