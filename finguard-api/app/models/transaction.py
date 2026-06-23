"""
Transaction model — individual financial transaction records.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ── Core financial fields ─────────────────────────────────────────────
    amount: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    description: Mapped[str | None] = mapped_column(Text)

    # ── Merchant / counterparty ───────────────────────────────────────────
    merchant_name: Mapped[str | None] = mapped_column(String(255), index=True)
    merchant_mcc: Mapped[str | None] = mapped_column(String(10))  # ISO 18245 code
    merchant_category: Mapped[str | None] = mapped_column(String(100))
    counterparty_name: Mapped[str | None] = mapped_column(String(255))
    counterparty_account: Mapped[str | None] = mapped_column(String(255))

    # ── Location ──────────────────────────────────────────────────────────
    location_lat: Mapped[float | None] = mapped_column(Numeric(9, 6))
    location_lon: Mapped[float | None] = mapped_column(Numeric(9, 6))
    location_city: Mapped[str | None] = mapped_column(String(100))
    location_country: Mapped[str | None] = mapped_column(String(2))  # ISO 3166-1

    # ── Channel & status ──────────────────────────────────────────────────
    channel: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unknown"
    )  # online | atm | pos | wire | ach | p2p | unknown
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="completed", index=True
    )  # pending | completed | failed | reversed

    # ── Timestamps ────────────────────────────────────────────────────────
    transaction_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    # ── Fraud / ML scoring ────────────────────────────────────────────────
    fraud_score: Mapped[float | None] = mapped_column(Numeric(5, 4), index=True)
    risk_level: Mapped[str | None] = mapped_column(
        String(20)
    )  # low | medium | high | critical
    is_flagged: Mapped[bool] = mapped_column(default=False, index=True)
    model_version: Mapped[str | None] = mapped_column(String(50))
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # ── Human review outcome (feedback loop) ─────────────────────────────
    is_fraud: Mapped[bool | None] = mapped_column()  # ground-truth label
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # External reference (bank / Plaid transaction id)
    external_id: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)

    # Relationships
    account: Mapped["Account"] = relationship(  # noqa: F821
        "Account", back_populates="transactions"
    )
    alerts: Mapped[list["Alert"]] = relationship(  # noqa: F821
        "Alert", back_populates="transaction"
    )

    def __repr__(self) -> str:
        return (
            f"<Transaction id={self.id} amount={self.amount} "
            f"fraud_score={self.fraud_score} status={self.status}>"
        )
