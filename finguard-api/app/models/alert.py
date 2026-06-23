"""
Alert model — fraud/risk alerts and case lifecycle management.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # ── References ────────────────────────────────────────────────────────
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="SET NULL"),
        index=True,
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ── Classification ────────────────────────────────────────────────────
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )  # critical | high | medium | low
    alert_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="fraud"
    )  # fraud | velocity | geo_anomaly | account_takeover | data_breach

    # ── Status / lifecycle ────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="open", index=True
    )  # open | investigating | resolved | false_positive

    # ── Assignment ────────────────────────────────────────────────────────
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # ── Detection metadata ────────────────────────────────────────────────
    rule_triggered: Mapped[str | None] = mapped_column(String(255))
    ml_score: Mapped[float | None] = mapped_column(Numeric(5, 4))
    model_version: Mapped[str | None] = mapped_column(String(50))

    # ── Resolution ────────────────────────────────────────────────────────
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_reason: Mapped[str | None] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text)

    # ── Notifications sent ────────────────────────────────────────────────
    notified_email: Mapped[bool] = mapped_column(default=False)
    notified_sms: Mapped[bool] = mapped_column(default=False)
    notified_push: Mapped[bool] = mapped_column(default=False)

    # Relationships
    transaction: Mapped["Transaction | None"] = relationship(  # noqa: F821
        "Transaction", back_populates="alerts"
    )
    account: Mapped["Account"] = relationship(  # noqa: F821
        "Account", back_populates="alerts"
    )
    assigned_to_user: Mapped["User | None"] = relationship(  # noqa: F821
        "User",
        back_populates="assigned_alerts",
        foreign_keys=[assigned_to],
    )

    def __repr__(self) -> str:
        return (
            f"<Alert id={self.id} severity={self.severity} status={self.status}>"
        )
