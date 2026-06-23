"""
Alert management router — /api/v1/alerts/*

All endpoints require analyst or admin role except GET /stats
which is available to all authenticated users.

Endpoints:
  GET    /              paginated list with filters
  GET    /stats         aggregate counts
  GET    /{id}          single alert
  PATCH  /{id}          update status / notes / severity
  POST   /{id}/resolve  resolve with reason
  POST   /{id}/false-positive  mark as false positive
  POST   /{id}/assign   assign to an analyst
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser, require_analyst_or_admin
from app.db.base import get_db
from app.schemas.alert import (
    AlertAssignRequest,
    AlertFilters,
    AlertListResponse,
    AlertResolveRequest,
    AlertResponse,
    AlertStatsResponse,
    AlertUpdate,
)
from app.services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["Alerts"])

DB = Annotated[AsyncSession, Depends(get_db)]
AnalystOrAdmin = Depends(require_analyst_or_admin)


@router.get(
    "",
    response_model=AlertListResponse,
    summary="List alerts with filters",
    dependencies=[AnalystOrAdmin],
)
async def list_alerts(
    current_user: CurrentUser,
    db: DB,
    account_id: UUID | None = Query(None),
    severity: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    alert_type: str | None = Query(None),
    assigned_to: UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
) -> AlertListResponse:
    from datetime import datetime

    filters = AlertFilters(
        account_id=account_id,
        severity=severity,
        status=status_filter,
        alert_type=alert_type,
        assigned_to=assigned_to,
        date_from=datetime.fromisoformat(date_from) if date_from else None,
        date_to=datetime.fromisoformat(date_to) if date_to else None,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return await AlertService(db).list_alerts(filters, current_user)


@router.get(
    "/stats",
    response_model=AlertStatsResponse,
    summary="Aggregate alert statistics",
)
async def get_stats(
    current_user: CurrentUser,
    db: DB,
    account_id: UUID | None = Query(None),
) -> AlertStatsResponse:
    return await AlertService(db).get_stats(account_id, current_user)


@router.get(
    "/{alert_id}",
    response_model=AlertResponse,
    summary="Get a single alert by ID",
    dependencies=[AnalystOrAdmin],
)
async def get_alert(
    alert_id: UUID,
    current_user: CurrentUser,
    db: DB,
) -> AlertResponse:
    return await AlertService(db).get_by_id(alert_id, current_user)


@router.patch(
    "/{alert_id}",
    response_model=AlertResponse,
    summary="Update alert status, notes, or severity",
    dependencies=[AnalystOrAdmin],
)
async def update_alert(
    alert_id: UUID,
    payload: AlertUpdate,
    current_user: CurrentUser,
    db: DB,
) -> AlertResponse:
    return await AlertService(db).update(alert_id, payload, current_user)


@router.post(
    "/{alert_id}/resolve",
    response_model=AlertResponse,
    summary="Resolve an alert with a reason",
    dependencies=[AnalystOrAdmin],
)
async def resolve_alert(
    alert_id: UUID,
    payload: AlertResolveRequest,
    current_user: CurrentUser,
    db: DB,
) -> AlertResponse:
    return await AlertService(db).resolve(alert_id, payload, current_user)


@router.post(
    "/{alert_id}/false-positive",
    response_model=AlertResponse,
    summary="Mark an alert as a false positive",
    dependencies=[AnalystOrAdmin],
)
async def mark_false_positive(
    alert_id: UUID,
    current_user: CurrentUser,
    db: DB,
    notes: str | None = Query(None),
) -> AlertResponse:
    return await AlertService(db).mark_false_positive(alert_id, notes, current_user)


@router.post(
    "/{alert_id}/assign",
    response_model=AlertResponse,
    summary="Assign an alert to an analyst",
    dependencies=[AnalystOrAdmin],
)
async def assign_alert(
    alert_id: UUID,
    payload: AlertAssignRequest,
    current_user: CurrentUser,
    db: DB,
) -> AlertResponse:
    return await AlertService(db).assign(alert_id, payload, current_user)
