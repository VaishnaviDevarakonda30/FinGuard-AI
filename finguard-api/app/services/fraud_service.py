"""
FraudService — orchestrates ML scoring, rule evaluation, alert creation,
and account risk score updates.

Flow for a single transaction:
  1. Build feature vector (static + velocity from DB)
  2. Evaluate rule engine (instant score floors)
  3. Run ML model (XGBoost / stub)
  4. Merge: final_score = max(ml_score, rule_floor)
  5. Persist fraud_score + risk_level on the Transaction row
  6. If score >= threshold → create/update Alert
  7. Update Account.risk_score (exponential moving average)
  8. Append RiskScoreHistory row
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import NotFoundException
from app.ml.features import FEATURE_COLUMNS, build_feature_vector, feature_vector_to_dict
from app.ml.model_registry import ModelRegistry
from app.ml.rules import evaluate_rules
from app.models.account import Account
from app.models.alert import Alert
from app.models.risk_score_history import RiskScoreHistory
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.fraud import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    FeatureContribution,
    ModelInfoResponse,
    PredictionRequest,
    PredictionResponse,
)
from app.schemas.transaction import TransactionResponse

log = structlog.get_logger(__name__)
settings = get_settings()

# EMA smoothing factor for account risk score updates
_EMA_ALPHA = 0.1
# Minimum ML score that triggers alert creation
_ALERT_THRESHOLD = settings.fraud_score_threshold_medium


class FraudService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._registry = ModelRegistry.get()

    # ── Core scoring logic ────────────────────────────────────────────────────

    async def _score_transaction_internal(
        self, tx: Transaction
    ) -> tuple[float, str, str, list[FeatureContribution], float]:
        """
        Returns (fraud_score, risk_level, rule_triggered, top_features, latency_ms).
        """
        t0 = time.perf_counter()

        # 1. Feature engineering
        fv = await build_feature_vector(tx, self.db)
        feature_dict = feature_vector_to_dict(fv)

        # 2. Rule engine
        rule_floor, rule_results, first_rule = evaluate_rules(feature_dict)

        # 3. ML model
        ml_score = self._registry.predict_score(fv)

        # 4. Merge scores — rules provide a minimum floor
        fraud_score = round(max(ml_score, rule_floor), 4)

        # 5. SHAP explanations (best-effort)
        shap_vals = self._registry.explain(fv)
        top_features = sorted(
            [
                FeatureContribution(
                    feature=FEATURE_COLUMNS[i],
                    value=float(fv[i]),
                    shap_contribution=float(shap_vals[i]),
                )
                for i in range(len(FEATURE_COLUMNS))
            ],
            key=lambda fc: abs(fc.shap_contribution),
            reverse=True,
        )[:10]  # return top-10 contributors

        risk_level = settings.risk_level_for_score(fraud_score)
        latency_ms = (time.perf_counter() - t0) * 1000

        log.info(
            "transaction_scored",
            tx_id=str(tx.id),
            ml_score=ml_score,
            rule_floor=rule_floor,
            fraud_score=fraud_score,
            risk_level=risk_level,
            latency_ms=round(latency_ms, 2),
        )
        return fraud_score, risk_level, first_rule or "", top_features, latency_ms

    # ── Score a persisted Transaction ─────────────────────────────────────────

    async def score_transaction(
        self, tx: Transaction, _user: User | None = None
    ) -> TransactionResponse:
        """Score a transaction already in the DB and persist results."""
        fraud_score, risk_level, rule_triggered, _, _ = await self._score_transaction_internal(tx)

        tx.fraud_score = fraud_score
        tx.risk_level = risk_level
        tx.is_flagged = fraud_score >= _ALERT_THRESHOLD
        tx.model_version = self._registry.version
        tx.scored_at = datetime.now(UTC)
        await self.db.flush()

        # Create or escalate alert when score crosses threshold
        if tx.is_flagged:
            await self._upsert_alert(tx, fraud_score, risk_level, rule_triggered)

        # Update account rolling risk score
        await self._update_account_risk(tx.account_id, fraud_score)

        return TransactionResponse.model_validate(tx)

    # ── Score a hypothetical (not yet persisted) ──────────────────────────────

    async def predict(self, payload: PredictionRequest) -> PredictionResponse:
        """
        Score a transaction that does NOT exist in the DB yet.
        Builds a transient Transaction object for feature extraction.
        """
        # Verify account exists
        acct_result = await self.db.execute(
            select(Account).where(Account.id == payload.account_id)
        )
        if not acct_result.scalar_one_or_none():
            raise NotFoundException(f"Account {payload.account_id} not found")

        # Transient (unsaved) tx for feature extraction
        tx = Transaction(
            account_id=payload.account_id,
            amount=payload.amount,
            currency=payload.currency,
            merchant_name=payload.merchant_name,
            merchant_mcc=payload.merchant_mcc,
            channel=payload.channel,
            transaction_at=payload.transaction_at,
            location_lat=payload.location_lat,
            location_lon=payload.location_lon,
            location_country=payload.location_country,
            status="pending",
        )

        fraud_score, risk_level, _, top_features, latency_ms = (
            await self._score_transaction_internal(tx)
        )

        return PredictionResponse(
            transaction_id=None,
            account_id=str(payload.account_id),
            fraud_score=fraud_score,
            risk_level=risk_level,
            recommended_action=settings.action_for_score(fraud_score),
            top_features=top_features,
            model_version=self._registry.version,
            latency_ms=round(latency_ms, 2),
            scored_at=datetime.now(UTC),
        )

    # ── Batch scoring ─────────────────────────────────────────────────────────

    async def batch_predict(
        self, payload: BatchPredictionRequest
    ) -> BatchPredictionResponse:
        t0 = time.perf_counter()
        results: list[PredictionResponse] = []
        failed = 0

        for tx_id in payload.transaction_ids:
            result = await self.db.execute(
                select(Transaction).where(Transaction.id == tx_id)
            )
            tx = result.scalar_one_or_none()
            if tx is None:
                failed += 1
                continue
            try:
                fraud_score, risk_level, _, top_features, latency_ms = (
                    await self._score_transaction_internal(tx)
                )
                # Persist
                tx.fraud_score = fraud_score
                tx.risk_level = risk_level
                tx.is_flagged = fraud_score >= _ALERT_THRESHOLD
                tx.model_version = self._registry.version
                tx.scored_at = datetime.now(UTC)
                await self.db.flush()

                if tx.is_flagged:
                    await self._upsert_alert(
                        tx, fraud_score, risk_level, ""
                    )

                results.append(
                    PredictionResponse(
                        transaction_id=str(tx.id),
                        account_id=str(tx.account_id),
                        fraud_score=fraud_score,
                        risk_level=risk_level,
                        recommended_action=settings.action_for_score(fraud_score),
                        top_features=top_features,
                        model_version=self._registry.version,
                        latency_ms=round(latency_ms, 2),
                        scored_at=datetime.now(UTC),
                    )
                )
            except Exception as exc:
                log.warning("batch_score_error", tx_id=str(tx_id), error=str(exc))
                failed += 1

        total_latency_ms = (time.perf_counter() - t0) * 1000
        return BatchPredictionResponse(
            results=results,
            scored=len(results),
            failed=failed,
            total_latency_ms=round(total_latency_ms, 2),
        )

    # ── Alert upsert ──────────────────────────────────────────────────────────

    async def _upsert_alert(
        self,
        tx: Transaction,
        fraud_score: float,
        risk_level: str,
        rule_triggered: str,
    ) -> Alert:
        """
        Create a new alert for this transaction, or escalate severity
        if one already exists in an open/investigating state.
        """
        existing = await self.db.execute(
            select(Alert).where(
                Alert.transaction_id == tx.id,
                Alert.status.in_(["open", "investigating"]),
            )
        )
        alert = existing.scalar_one_or_none()

        if alert:
            # Escalate if new score is higher
            if fraud_score > (alert.ml_score or 0):
                alert.ml_score = fraud_score
                alert.severity = risk_level
                alert.rule_triggered = rule_triggered or alert.rule_triggered
        else:
            alert = Alert(
                transaction_id=tx.id,
                account_id=tx.account_id,
                severity=risk_level,
                alert_type=self._classify_alert_type(rule_triggered),
                status="open",
                rule_triggered=rule_triggered or None,
                ml_score=fraud_score,
                model_version=self._registry.version,
            )
            self.db.add(alert)

        await self.db.flush()
        log.info(
            "alert_created_or_updated",
            alert_id=str(alert.id),
            tx_id=str(tx.id),
            severity=risk_level,
        )
        return alert

    def _classify_alert_type(self, rule_name: str) -> str:
        mapping = {
            "multi_country_24h": "geo_anomaly",
            "foreign_new_merchant": "geo_anomaly",
            "velocity_count_1h": "velocity",
            "velocity_sum_1h": "velocity",
            "large_amount": "fraud",
            "night_high_value": "fraud",
            "high_risk_mcc": "fraud",
        }
        return mapping.get(rule_name, "fraud")

    # ── Account risk score update ─────────────────────────────────────────────

    async def _update_account_risk(self, account_id: UUID, new_score: float) -> None:
        result = await self.db.execute(
            select(Account).where(Account.id == account_id)
        )
        account = result.scalar_one_or_none()
        if not account:
            return

        current = float(account.risk_score or 0.0)
        # Exponential moving average — weight recent scores more heavily
        updated = round(_EMA_ALPHA * new_score + (1 - _EMA_ALPHA) * current, 4)
        account.risk_score = updated
        account.risk_level = settings.risk_level_for_score(updated)

        # Append history row
        history = RiskScoreHistory(
            entity_type="account",
            entity_id=account_id,
            score=updated,
            risk_level=account.risk_level,
            model_version=self._registry.version,
        )
        self.db.add(history)
        await self.db.flush()

    # ── Model info ────────────────────────────────────────────────────────────

    def get_model_info(self) -> ModelInfoResponse:
        from app.ml.features import FEATURE_COLUMNS

        version = self._registry.version
        return ModelInfoResponse(
            model_version=version,
            feature_count=len(FEATURE_COLUMNS),
            feature_columns=FEATURE_COLUMNS,
            thresholds={
                "medium": settings.fraud_score_threshold_medium,
                "high": settings.fraud_score_threshold_high,
                "critical": settings.fraud_score_threshold_critical,
            },
            status="stub" if version == "stub" else "loaded",
        )

    # ── Reload model ──────────────────────────────────────────────────────────

    def reload_model(self) -> ModelInfoResponse:
        self._registry.reload()
        return self.get_model_info()
