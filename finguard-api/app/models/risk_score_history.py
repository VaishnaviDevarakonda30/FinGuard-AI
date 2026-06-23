"""
RiskScoreHistory — time-series log of risk scores for accounts and users.
Used for trend analysis and drift detection.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RiskScoreHistory(Base):
    __tablename__ = "risk_score_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Polymorphic entity reference (avoids FK to multiple tables)
    entity_type: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # "account" | "user"
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )

    # Score snapshot
    score: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)

    # Which model produced this score
    model_id: Mapped[str | None] = mapped_column(String(100))
    model_version: Mapped[str | None] = mapped_column(String(50))

    # Override Base.created_at with a more explicit timestamp name
    scored_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    def __repr__(self) -> str:
        return (
            f"<RiskScoreHistory entity={self.entity_type}/{self.entity_id} "
            f"score={self.score} at={self.scored_at}>"
        )
