"""
AccountService — create, list, link, and risk-profile financial accounts.
Account numbers are AES-256-GCM encrypted before storage.
"""

from __future__ import annotations

from uuid import UUID

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.core.security import decrypt_field, encrypt_field
from app.models.account import Account
from app.models.alert import Alert
from app.models.risk_score_history import RiskScoreHistory
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.account import (
    AccountCreate,
    AccountLinkRequest,
    AccountResponse,
    AccountRiskProfile,
    RiskScorePoint,
)

log = structlog.get_logger(__name__)


class AccountService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Ownership guard ───────────────────────────────────────────────────────

    async def _get_account_or_403(self, account_id: UUID, user: User) -> Account:
        result = await self.db.execute(
            select(Account).where(Account.id == account_id)
        )
        account = result.scalar_one_or_none()
        if not account:
            raise NotFoundException(f"Account {account_id} not found")
        if user.role not in ("admin", "analyst") and account.user_id != user.id:
            raise ForbiddenException("You do not own this account")
        return account

    # ── Create (manual entry) ─────────────────────────────────────────────────

    async def create(self, payload: AccountCreate, user: User) -> AccountResponse:
        account = Account(
            user_id=user.id,
            institution=payload.institution,
            account_number_encrypted=encrypt_field(payload.account_number),
            account_type=payload.account_type,
            currency=payload.currency.upper(),
        )
        self.db.add(account)
        await self.db.flush()
        log.info("account_created", account_id=str(account.id), user_id=str(user.id))
        return AccountResponse.model_validate(account)

    # ── Link via external ID (Plaid / Open Banking) ───────────────────────────

    async def link(self, payload: AccountLinkRequest, user: User) -> AccountResponse:
        # Check for duplicate external link
        existing = await self.db.execute(
            select(Account).where(
                Account.user_id == user.id,
                Account.external_account_id == payload.external_account_id,
            )
        )
        if existing.scalar_one_or_none():
            raise NotFoundException(
                f"Account with external ID '{payload.external_account_id}' already linked"
            )

        account = Account(
            user_id=user.id,
            institution=payload.institution,
            # Placeholder encrypted value — real account number arrives via webhook sync
            account_number_encrypted=encrypt_field("linked-" + payload.external_account_id[:8]),
            account_type=payload.account_type,
            currency=payload.currency.upper(),
            external_account_id=payload.external_account_id,
            is_linked=True,
        )
        self.db.add(account)
        await self.db.flush()
        log.info("account_linked", account_id=str(account.id), user_id=str(user.id))
        return AccountResponse.model_validate(account)

    # ── List ──────────────────────────────────────────────────────────────────

    async def list_accounts(self, user: User) -> list[AccountResponse]:
        if user.role in ("admin", "analyst"):
            result = await self.db.execute(select(Account))
        else:
            result = await self.db.execute(
                select(Account).where(Account.user_id == user.id)
            )
        accounts = result.scalars().all()
        return [AccountResponse.model_validate(a) for a in accounts]

    # ── Delete ────────────────────────────────────────────────────────────────

    async def delete(self, account_id: UUID, user: User) -> None:
        account = await self._get_account_or_403(account_id, user)
        await self.db.delete(account)
        await self.db.flush()
        log.info("account_deleted", account_id=str(account_id), user_id=str(user.id))

    # ── Risk profile ──────────────────────────────────────────────────────────

    async def get_risk_profile(
        self, account_id: UUID, user: User
    ) -> AccountRiskProfile:
        account = await self._get_account_or_403(account_id, user)

        # Transaction counts
        tx_result = await self.db.execute(
            select(
                func.count(Transaction.id).label("total"),
                func.count(Transaction.id)
                .filter(Transaction.is_flagged.is_(True))
                .label("flagged"),
            ).where(Transaction.account_id == account_id)
        )
        tx_row = tx_result.one()

        # Open alerts
        alert_result = await self.db.execute(
            select(func.count(Alert.id)).where(
                Alert.account_id == account_id,
                Alert.status.in_(["open", "investigating"]),
            )
        )
        open_alerts: int = alert_result.scalar_one()

        # Risk score history (last 30 entries)
        history_result = await self.db.execute(
            select(RiskScoreHistory)
            .where(
                RiskScoreHistory.entity_type == "account",
                RiskScoreHistory.entity_id == account_id,
            )
            .order_by(RiskScoreHistory.scored_at.desc())
            .limit(30)
        )
        history = history_result.scalars().all()

        return AccountRiskProfile(
            account_id=account_id,
            risk_score=float(account.risk_score) if account.risk_score else None,
            risk_level=account.risk_level,
            score_history=[
                RiskScorePoint(
                    score=float(h.score),
                    risk_level=h.risk_level,
                    scored_at=h.scored_at,
                    model_version=h.model_version,
                )
                for h in reversed(history)   # chronological order
            ],
            transaction_count=tx_row.total,
            flagged_transaction_count=tx_row.flagged,
            open_alert_count=open_alerts,
        )
