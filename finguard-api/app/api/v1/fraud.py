"""
Fraud prediction router — /api/v1/fraud/*

Endpoints:
  POST  /score              Score a hypothetical transaction (not persisted)
  POST  /score/batch        Batch score up to 100 existing transactions
  GET   /model/info         Model version, features, thresholds
  POST  /model/reload       Hot-reload model artifact (admin only)
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser, require_admin
from app.db.base import get_db
from app.schemas.fraud import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    ModelInfoResponse,
    PredictionRequest,
    PredictionResponse,
)
from app.services.fraud_service import FraudService

router = APIRouter(prefix="/fraud", tags=["Fraud Prediction"])

DB = Annotated[AsyncSession, Depends(get_db)]


@router.post(
    "/score",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Score a hypothetical transaction for fraud probability",
    description=(
        "Accepts transaction data, runs feature engineering + rule engine + "
        "ML model, and returns a fraud score without persisting anything."
    ),
)
async def score_transaction(
    payload: PredictionRequest,
    current_user: CurrentUser,
    db: DB,
) -> PredictionResponse:
    return await FraudService(db).predict(payload)


@router.post(
    "/score/batch",
    response_model=BatchPredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch score up to 100 existing transactions",
    description=(
        "Scores a list of transaction IDs already in the database. "
        "Updates fraud_score and risk_level on each transaction and creates "
        "alerts where necessary."
    ),
    dependencies=[Depends(require_admin)],
)
async def batch_score(
    payload: BatchPredictionRequest,
    current_user: CurrentUser,
    db: DB,
) -> BatchPredictionResponse:
    return await FraudService(db).batch_predict(payload)


@router.get(
    "/model/info",
    response_model=ModelInfoResponse,
    summary="Retrieve current model version, feature list, and score thresholds",
)
async def get_model_info(
    current_user: CurrentUser,
    db: DB,
) -> ModelInfoResponse:
    return FraudService(db).get_model_info()


@router.post(
    "/model/reload",
    response_model=ModelInfoResponse,
    summary="Hot-reload the fraud model artifact from disk (admin only)",
    dependencies=[Depends(require_admin)],
)
async def reload_model(
    current_user: CurrentUser,
    db: DB,
) -> ModelInfoResponse:
    return FraudService(db).reload_model()
