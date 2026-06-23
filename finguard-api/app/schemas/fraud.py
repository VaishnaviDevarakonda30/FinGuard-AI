"""
Pydantic schemas for fraud prediction request / response bodies.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FeatureContribution(BaseModel):
    feature: str
    value: float
    shap_contribution: float


class PredictionRequest(BaseModel):
    """Used for the direct /score endpoint (without an existing transaction record)."""
    account_id: UUID
    amount: float = Field(..., gt=0)
    currency: str = Field("USD", min_length=3, max_length=3)
    merchant_name: str | None = None
    merchant_mcc: str | None = None
    channel: str = Field("unknown", pattern="^(online|atm|pos|wire|ach|p2p|unknown)$")
    transaction_at: datetime
    location_lat: float | None = None
    location_lon: float | None = None
    location_country: str | None = Field(None, min_length=2, max_length=2)
    external_id: str | None = None


class PredictionResponse(BaseModel):
    transaction_id: str | None   # None when scoring a hypothetical (not persisted)
    account_id: str
    fraud_score: float           # 0.0 – 1.0
    risk_level: str              # low | medium | high | critical
    recommended_action: str      # allow | review | block
    top_features: list[FeatureContribution]
    model_version: str
    latency_ms: float
    scored_at: datetime


class BatchPredictionItem(BaseModel):
    transaction_id: UUID


class BatchPredictionRequest(BaseModel):
    transaction_ids: list[UUID] = Field(..., min_length=1, max_length=100)


class BatchPredictionResponse(BaseModel):
    results: list[PredictionResponse]
    scored: int
    failed: int
    total_latency_ms: float


class ModelInfoResponse(BaseModel):
    model_version: str
    feature_count: int
    feature_columns: list[str]
    thresholds: dict[str, float]
    status: str   # loaded | stub


class RuleEvaluationResult(BaseModel):
    name: str          # matches Rule.name used in rules.py
    triggered: bool
    reason: str | None = None
