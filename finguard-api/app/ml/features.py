"""
Feature engineering for fraud detection.

Computes two classes of features:
  1. Static features   — derived from the transaction record itself
  2. Velocity features — rolling-window aggregates over recent history
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from uuid import UUID

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import Transaction

# ── Feature vector column order (must match training pipeline) ────────────────
FEATURE_COLUMNS: list[str] = [
    # Static amount
    "amount_log",
    "amount_usd",
    # Temporal
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "is_night",
    # Channel one-hot
    "channel_online",
    "channel_atm",
    "channel_pos",
    "channel_wire",
    "channel_ach",
    "channel_p2p",
    "channel_unknown",
    # MCC risk bucket (0=low, 1=medium, 2=high)
    "mcc_risk_bucket",
    # Velocity 1 h
    "tx_count_1h",
    "tx_sum_1h",
    "tx_avg_1h",
    # Velocity 6 h
    "tx_count_6h",
    "tx_sum_6h",
    # Velocity 24 h
    "tx_count_24h",
    "tx_sum_24h",
    "unique_merchants_24h",
    "unique_countries_24h",
    # Velocity 7 d
    "tx_count_7d",
    "tx_sum_7d",
    # Location
    "has_location",
    "is_foreign",
    # Merchant familiarity
    "seen_merchant_before",
]

# MCC codes associated with elevated fraud rates
_HIGH_RISK_MCC = frozenset({"4829", "6010", "6011", "6051", "7995"})
_MEDIUM_RISK_MCC = frozenset({"5941", "5945", "5999", "5411", "4111", "4121", "7011", "7999"})


def _mcc_risk(mcc: str | None) -> int:
    if mcc in _HIGH_RISK_MCC:
        return 2
    if mcc in _MEDIUM_RISK_MCC:
        return 1
    return 0


def _channel_one_hot(channel: str) -> dict[str, int]:
    channels = ["online", "atm", "pos", "wire", "ach", "p2p", "unknown"]
    return {f"channel_{c}": int(channel == c) for c in channels}


async def _velocity(
    db: AsyncSession,
    account_id: UUID,
    reference_time: datetime,
    window_hours: int,
) -> dict[str, float]:
    since = reference_time - timedelta(hours=window_hours)
    result = await db.execute(
        select(
            func.count(Transaction.id).label("count"),
            func.coalesce(func.sum(Transaction.amount), 0).label("sum"),
            func.coalesce(func.avg(Transaction.amount), 0).label("avg"),
            func.count(func.distinct(Transaction.merchant_name)).label("unique_merchants"),
            func.count(func.distinct(Transaction.location_country)).label("unique_countries"),
        ).where(
            Transaction.account_id == account_id,
            Transaction.transaction_at >= since,
            Transaction.transaction_at < reference_time,
            Transaction.status != "failed",
        )
    )
    row = result.one()
    return {
        "count": float(row.count),
        "sum": float(row.sum),
        "avg": float(row.avg),
        "unique_merchants": float(row.unique_merchants),
        "unique_countries": float(row.unique_countries),
    }


async def _seen_merchant_before(
    db: AsyncSession,
    account_id: UUID,
    merchant_name: str | None,
    reference_time: datetime,
) -> bool:
    if not merchant_name:
        return False
    result = await db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.account_id == account_id,
            Transaction.merchant_name == merchant_name,
            Transaction.transaction_at < reference_time,
        )
    )
    return (result.scalar_one() or 0) > 0


async def build_feature_vector(tx: Transaction, db: AsyncSession) -> np.ndarray:
    """Return a 1-D float32 array aligned with FEATURE_COLUMNS."""
    ts: datetime = tx.transaction_at
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)

    amount = float(tx.amount)
    ch = _channel_one_hot(tx.channel or "unknown")

    v1h = await _velocity(db, tx.account_id, ts, 1)
    v6h = await _velocity(db, tx.account_id, ts, 6)
    v24h = await _velocity(db, tx.account_id, ts, 24)
    v7d = await _velocity(db, tx.account_id, ts, 168)
    seen = await _seen_merchant_before(db, tx.account_id, tx.merchant_name, ts)

    feature_map: dict[str, float] = {
        "amount_log": math.log1p(amount),
        "amount_usd": amount,
        "hour_of_day": float(ts.hour),
        "day_of_week": float(ts.weekday()),
        "is_weekend": float(ts.weekday() >= 5),
        "is_night": float(ts.hour < 6),
        **{k: float(v) for k, v in ch.items()},
        "mcc_risk_bucket": float(_mcc_risk(tx.merchant_mcc)),
        "tx_count_1h": v1h["count"],
        "tx_sum_1h": v1h["sum"],
        "tx_avg_1h": v1h["avg"],
        "tx_count_6h": v6h["count"],
        "tx_sum_6h": v6h["sum"],
        "tx_count_24h": v24h["count"],
        "tx_sum_24h": v24h["sum"],
        "unique_merchants_24h": v24h["unique_merchants"],
        "unique_countries_24h": v24h["unique_countries"],
        "tx_count_7d": v7d["count"],
        "tx_sum_7d": v7d["sum"],
        "has_location": float(tx.location_lat is not None),
        "is_foreign": float(
            tx.location_country is not None and tx.location_country != "US"
        ),
        "seen_merchant_before": float(seen),
    }

    return np.array([feature_map[col] for col in FEATURE_COLUMNS], dtype=np.float32)


def feature_vector_to_dict(vector: np.ndarray) -> dict[str, float]:
    return dict(zip(FEATURE_COLUMNS, vector.tolist()))
