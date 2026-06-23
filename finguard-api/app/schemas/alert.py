"""
Pydantic schemas for Alert request/response bodies.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AlertResponse(BaseModel):
    id: UUID
    transaction_id: UUID | None
    account_id: UUID
    severity: str
    alert_type: str
    status: str
    assigned_to: UUID | None
    assigned_at: datetime | None
    rule_triggered: str | None
    ml_score: float | None
    model_version: str | None
    resolved_at: datetime | None
    resolution_reason: str | None
    notes: str | None
    notified_email: bool
    notified_sms: bool
    notified_push: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlertUpdate(BaseModel):
    """Partial update — analyst can change status, notes, severity."""
    status: str | None = Field(
        None,
        pattern="^(open|investigating|resolved|false_positive)$",
    )
    notes: str | None = Field(None, max_length=2000)
    severity: str | None = Field(
        None, pattern="^(critical|high|medium|low)$"
    )


class AlertResolveRequest(BaseModel):
    resolution_reason: str = Field(..., min_length=3, max_length=255)
    notes: str | None = Field(None, max_length=2000)


class AlertAssignRequest(BaseModel):
    analyst_id: UUID


class AlertListResponse(BaseModel):
    items: list[AlertResponse]
    meta: "AlertPaginationMeta"


class AlertPaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class AlertFilters(BaseModel):
    account_id: UUID | None = None
    severity: str | None = None
    status: str | None = None
    alert_type: str | None = None
    assigned_to: UUID | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    sort_by: str = Field("created_at", pattern="^(created_at|severity|ml_score|status)$")
    sort_order: str = Field("desc", pattern="^(asc|desc)$")


class AlertStatsResponse(BaseModel):
    total: int
    by_severity: dict[str, int]
    by_status: dict[str, int]
    by_type: dict[str, int]
    avg_resolution_hours: float | None
