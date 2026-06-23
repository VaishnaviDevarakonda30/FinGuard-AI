"""
Unit tests for feature engineering — no HTTP, no DB (uses mocks).
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import numpy as np
import pytest

from app.ml.features import (
    FEATURE_COLUMNS,
    _channel_one_hot,
    _mcc_risk,
    build_feature_vector,
)
from app.ml.rules import evaluate_rules
from app.models.transaction import Transaction


def _make_tx(**kwargs) -> Transaction:
    defaults = dict(
        id=uuid4(),
        account_id=uuid4(),
        amount=100.0,
        currency="USD",
        channel="online",
        status="completed",
        transaction_at=datetime(2024, 6, 15, 14, 30, tzinfo=UTC),
        merchant_name="Test Shop",
        merchant_mcc="5411",
        location_lat=None,
        location_lon=None,
        location_country=None,
    )
    defaults.update(kwargs)
    tx = MagicMock(spec=Transaction)
    for k, v in defaults.items():
        setattr(tx, k, v)
    return tx


class TestMccRisk:
    def test_high_risk_mcc(self):
        assert _mcc_risk("6051") == 2  # cryptocurrency

    def test_medium_risk_mcc(self):
        assert _mcc_risk("5941") == 1

    def test_low_risk_mcc(self):
        assert _mcc_risk("5411") == 0

    def test_none_mcc(self):
        assert _mcc_risk(None) == 0


class TestChannelOneHot:
    def test_online_channel(self):
        result = _channel_one_hot("online")
        assert result["channel_online"] == 1
        assert result["channel_atm"] == 0

    def test_unknown_channel(self):
        result = _channel_one_hot("unknown")
        assert result["channel_unknown"] == 1
        assert sum(result.values()) == 1


class TestFeatureVector:
    @pytest.mark.asyncio
    async def test_vector_length(self):
        tx = _make_tx()
        mock_db = AsyncMock()

        # Mock velocity queries to return zeros
        mock_result = MagicMock()
        mock_result.one.return_value = MagicMock(
            count=0, sum=0, avg=0, unique_merchants=0, unique_countries=0
        )
        mock_result.scalar_one.return_value = 0
        mock_db.execute = AsyncMock(return_value=mock_result)

        fv = await build_feature_vector(tx, mock_db)

        assert isinstance(fv, np.ndarray)
        assert len(fv) == len(FEATURE_COLUMNS)
        assert fv.dtype == np.float32

    @pytest.mark.asyncio
    async def test_night_flag(self):
        tx = _make_tx(
            transaction_at=datetime(2024, 6, 15, 2, 0, tzinfo=UTC)  # 2 AM
        )
        mock_db = AsyncMock()
        mock_result = MagicMock()
        mock_result.one.return_value = MagicMock(
            count=0, sum=0, avg=0, unique_merchants=0, unique_countries=0
        )
        mock_result.scalar_one.return_value = 0
        mock_db.execute = AsyncMock(return_value=mock_result)

        fv = await build_feature_vector(tx, mock_db)
        night_idx = FEATURE_COLUMNS.index("is_night")
        assert fv[night_idx] == 1.0


class TestRuleEngine:
    def test_large_amount_triggers(self):
        ctx = {k: 0.0 for k in FEATURE_COLUMNS}
        ctx["amount_usd"] = 15_000.0
        floor, results, first_rule = evaluate_rules(ctx)
        assert first_rule == "large_amount"
        assert floor >= 0.5

    def test_velocity_triggers(self):
        ctx = {k: 0.0 for k in FEATURE_COLUMNS}
        ctx["amount_usd"] = 10.0
        ctx["tx_count_1h"] = 10.0
        floor, results, first_rule = evaluate_rules(ctx)
        assert first_rule == "velocity_count_1h"

    def test_no_rules_fire_for_normal_tx(self):
        ctx = {k: 0.0 for k in FEATURE_COLUMNS}
        ctx["amount_usd"] = 50.0
        ctx["tx_count_1h"] = 1.0
        ctx["seen_merchant_before"] = 1.0
        floor, results, first_rule = evaluate_rules(ctx)
        assert floor == 0.0
        assert first_rule is None
