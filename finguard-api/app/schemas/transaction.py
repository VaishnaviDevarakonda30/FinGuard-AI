"""
Pydantic schemas for Transaction request/response bodies.
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


# ── Shared sub-models ─────────────────────────────────────────────────────────

class GeoPoint(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    city: str | None = None
    country: str | None = Field(None, min_length=2, max_length=2)


# ── Create ────────────────────────────────────────────────────────────────────

class TransactionCreate(BaseModel):
    account_id: UUID
    amount: Decimal = Field(..., gt=0, max_digits=15, decimal_places=2)
    currency: str = Field("USD", min_length=3, max_length=3)
    description: str | None = Field(None, max_length=500)

    merchant_name: str | None = Field(None, max_length=255)
    merchant_mcc: str | None = Field(None, max_length=10)
    merchant_category: str | None = Field(None, max_length=100)
    counterparty_name: str | None = Field(None, max_length=255)
    counterparty_account: str | None = Field(None, max_length=255)

    location: GeoPoint | None = None

    channel: str = Field(
        "unknown",
        pattern="^(online|atm|pos|wire|ach|p2p|unknown)$",
    )
    status: str = Field(
        "completed",
        pattern="^(pending|completed|failed|reversed)$",
    )
    transaction_at: datetime

    external_id: str | None = Field(None, max_length=255)

    @field_validator("currency")
    @classmethod
    def currency_upper(cls, v: str) -> str:
        return v.upper()


class TransactionUpdate(BaseModel):
    """Partial update — all fields optional."""
    description: str | None = Field(None, max_length=500)
    status: str | None = Field(None, pattern="^(pending|completed|failed|reversed)$")
    merchant_name: str | None = Field(None, max_length=255)
    merchant_category: str | None = Field(None, max_length=100)


class TransactionFeedback(BaseModel):
    """Analyst feedback for the model training loop."""
    is_fraud: bool
    notes: str | None = Field(None, max_length=1000)


# ── Response ──────────────────────────────────────────────────────────────────

class TransactionResponse(BaseModel):
    id: UUID
    account_id: UUID
    amount: Decimal
    currency: str
    description: str | None
    merchant_name: str | None
    merchant_mcc: str | None
    merchant_category: str | None
    counterparty_name: str | None
    location_lat: float | None
    location_lon: float | None
    location_city: str | None
    location_country: str | None
    channel: str
    status: str
    transaction_at: datetime
    fraud_score: float | None
    risk_level: str | None
    is_flagged: bool
    model_version: str | None
    scored_at: datetime | None
    is_fraud: bool | None
    external_id: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── List / pagination ─────────────────────────────────────────────────────────

class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    meta: PaginationMeta


# ── Filters ───────────────────────────────────────────────────────────────────

class TransactionFilters(BaseModel):
    """Query-parameter filter bag — all optional."""
    account_id: UUID | None = None
    status: str | None = None
    channel: str | None = None
    risk_level: str | None = None
    is_flagged: bool | None = None
    min_amount: Decimal | None = Field(None, ge=0)
    max_amount: Decimal | None = Field(None, ge=0)
    merchant_name: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    sort_by: str = Field("transaction_at", pattern="^(transaction_at|amount|fraud_score|created_at)$")
    sort_order: str = Field("desc", pattern="^(asc|desc)$")

    @model_validator(mode="after")
    def validate_date_range(self) -> "TransactionFilters":
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be before date_to")
        return self

    @model_validator(mode="after")
    def validate_amount_range(self) -> "TransactionFilters":
        if (
            self.min_amount is not None
            and self.max_amount is not None
            and self.min_amount > self.max_amount
        ):
            raise ValueError("min_amount must be ≤ max_amount")
        return self


# ── Summary / analytics ───────────────────────────────────────────────────────

class TransactionSummary(BaseModel):
    total_count: int
    total_amount: Decimal
    flagged_count: int
    flagged_amount: Decimal
    avg_fraud_score: float | None
    by_channel: dict[str, int]
    by_risk_level: dict[str, int]
    by_status: dict[str, int]
