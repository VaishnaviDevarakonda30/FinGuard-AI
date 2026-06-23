"""
Rule-based fraud detection layer.

Rules run synchronously before the ML model.  A triggered rule
raises the minimum fraud score to the rule's floor and sets the
rule_triggered field on the alert.

This is intentionally separate from the ML model so rules can be
updated / toggled without retraining.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from app.schemas.fraud import RuleEvaluationResult


@dataclass
class Rule:
    name: str
    description: str
    # Receives the raw feature dict and the transaction dict; returns (triggered, reason)
    evaluate: Callable[[dict], tuple[bool, str | None]]
    # Minimum fraud_score floor when this rule fires
    score_floor: float = 0.5


# ── Rule definitions ──────────────────────────────────────────────────────────

def _rule_large_amount(ctx: dict) -> tuple[bool, str | None]:
    """Flag single transactions over $10,000."""
    if ctx["amount_usd"] > 10_000:
        return True, f"Amount ${ctx['amount_usd']:,.0f} exceeds $10,000 threshold"
    return False, None


def _rule_velocity_1h(ctx: dict) -> tuple[bool, str | None]:
    """More than 5 transactions in the last hour."""
    if ctx["tx_count_1h"] > 5:
        return True, f"{int(ctx['tx_count_1h'])} transactions in past 1 hour"
    return False, None


def _rule_velocity_sum_1h(ctx: dict) -> tuple[bool, str | None]:
    """Total spend > $3,000 in the last hour."""
    if ctx["tx_sum_1h"] > 3_000:
        return True, f"Total spend ${ctx['tx_sum_1h']:,.0f} in past 1 hour exceeds $3,000"
    return False, None


def _rule_night_high_value(ctx: dict) -> tuple[bool, str | None]:
    """High-value transaction between midnight and 5 AM."""
    if ctx["is_night"] and ctx["amount_usd"] > 1_000:
        return True, f"High-value (${ctx['amount_usd']:,.0f}) nighttime transaction"
    return False, None


def _rule_foreign_new_merchant(ctx: dict) -> tuple[bool, str | None]:
    """Foreign transaction at a merchant never seen before."""
    if ctx["is_foreign"] and not ctx["seen_merchant_before"]:
        return True, "Foreign transaction at unseen merchant"
    return False, None


def _rule_high_risk_mcc(ctx: dict) -> tuple[bool, str | None]:
    """Transaction at a high-risk merchant category."""
    if ctx["mcc_risk_bucket"] >= 2:
        return True, "Transaction at high-risk merchant category (MCC)"
    return False, None


def _rule_unique_countries_24h(ctx: dict) -> tuple[bool, str | None]:
    """Transactions in 3+ different countries within 24 hours."""
    if ctx["unique_countries_24h"] >= 3:
        return True, f"{int(ctx['unique_countries_24h'])} countries in past 24 hours"
    return False, None


RULES: list[Rule] = [
    Rule("large_amount",         "Single transaction > $10k",            _rule_large_amount,          score_floor=0.55),
    Rule("velocity_count_1h",    ">5 transactions in 1 hour",            _rule_velocity_1h,           score_floor=0.50),
    Rule("velocity_sum_1h",      "Spend > $3k in 1 hour",               _rule_velocity_sum_1h,       score_floor=0.55),
    Rule("night_high_value",     "High-value nighttime transaction",     _rule_night_high_value,      score_floor=0.45),
    Rule("foreign_new_merchant", "Foreign + unseen merchant",            _rule_foreign_new_merchant,  score_floor=0.50),
    Rule("high_risk_mcc",        "High-risk merchant category",          _rule_high_risk_mcc,         score_floor=0.45),
    Rule("multi_country_24h",    "3+ countries in 24 hours",            _rule_unique_countries_24h,  score_floor=0.70),
]


def evaluate_rules(feature_dict: dict) -> tuple[float, list[RuleEvaluationResult], str | None]:
    """
    Run all rules against the feature dict.

    Returns:
        score_floor  — highest floor score from triggered rules (0.0 if none)
        results      — list of RuleEvaluationResult for each rule
        first_rule   — name of the first triggered rule, or None
    """
    score_floor = 0.0
    first_rule: str | None = None
    results: list[RuleEvaluationResult] = []

    for rule in RULES:
        triggered, reason = rule.evaluate(feature_dict)
        results.append(RuleEvaluationResult(name=rule.name, triggered=triggered, reason=reason))
        if triggered:
            if first_rule is None:
                first_rule = rule.name
            score_floor = max(score_floor, rule.score_floor)

    return score_floor, results, first_rule
