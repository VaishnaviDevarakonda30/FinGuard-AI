"""
Account model — a financial account linked to a user.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Institution details
    institution: Mapped[str] = mapped_column(String(255), nullable=False)
    # account_number is stored AES-256 encrypted at the application layer
    account_number_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    account_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="checking"
    )  # checking | savings | credit | investment
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")

    # Current risk profile (0.0000 – 1.0000)
    risk_score: Mapped[float | None] = mapped_column(Numeric(5, 4))
    risk_level: Mapped[str | None] = mapped_column(
        String(20)
    )  # low | medium | high | critical

    # Plaid / Open Banking integration reference
    external_account_id: Mapped[str | None] = mapped_column(String(255), index=True)
    is_linked: Mapped[bool] = mapped_column(default=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="accounts")  # noqa: F821
    transactions: Mapped[list["Transaction"]] = relationship(  # noqa: F821
        "Transaction", back_populates="account", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(  # noqa: F821
        "Alert", back_populates="account"
    )
    risk_score_history: Mapped[list["RiskScoreHistory"]] = relationship(  # noqa: F821
        "RiskScoreHistory",
        primaryjoin="and_(RiskScoreHistory.entity_type=='account', "
        "foreign(RiskScoreHistory.entity_id)==Account.id)",
        viewonly=True,
    )

    def __repr__(self) -> str:
        return f"<Account id={self.id} institution={self.institution} type={self.account_type}>"
