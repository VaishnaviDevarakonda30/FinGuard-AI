"""
Pydantic schemas for Account request/response bodies.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AccountCreate(BaseModel):
    institution: str = Field(..., min_length=1, max_length=255)
    account_number: str = Field(..., min_length=4, max_length=64)
    account_type: str = Field(
        "checking",
        pattern="^(checking|savings|credit|investment)$",
    )
    currency: str = Field("USD", min_length=3, max_length=3)


class AccountLinkRequest(BaseModel):
    """Link an account via Plaid / Open Banking external ID."""
    external_account_id: str = Field(..., min_length=1, max_length=255)
    institution: str = Field(..., min_length=1, max_length=255)
    account_type: str = Field(
        "checking",
        pattern="^(checking|savings|credit|investment)$",
    )
    currency: str = Field("USD", min_length=3, max_length=3)


class AccountResponse(BaseModel):
    id: UUID
    user_id: UUID
    institution: str
    account_type: str
    currency: str
    risk_score: float | None
    risk_level: str | None
    is_linked: bool
    last_synced_at: datetime | None
    created_at: datetime
    # account_number intentionally omitted from responses

    model_config = {"from_attributes": True}


class AccountRiskProfile(BaseModel):
    account_id: UUID
    risk_score: float | None
    risk_level: str | None
    score_history: list["RiskScorePoint"]
    transaction_count: int
    flagged_transaction_count: int
    open_alert_count: int


class RiskScorePoint(BaseModel):
    score: float
    risk_level: str
    scored_at: datetime
    model_version: str | None
