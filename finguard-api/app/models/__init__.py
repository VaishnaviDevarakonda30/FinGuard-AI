"""
Import all models here so Alembic's env.py picks them up via Base.metadata.
"""

from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.alert import Alert
from app.models.risk_score_history import RiskScoreHistory

__all__ = ["User", "Account", "Transaction", "Alert", "RiskScoreHistory"]
