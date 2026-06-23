"""
AlertService — CRUD, lifecycle transitions, assignment, and stats for alerts.
"""

from __future__ import annotations

from datetime import UTC, datetime
from math import ceil
from uuid import UUID

import structlog
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException, UnprocessableException
from app.models.alert import Alert
from app.models.user import User
from app.schemas.alert import (
    AlertAssignRequest,
    AlertFilters,
    AlertListResponse,
    AlertPaginationMeta,
    AlertResolveRequest,
    AlertResponse,
    AlertStatsResponse,
    AlertUpdate,
)

log = structlog.get_logger(__name__)

# Valid status transitions
_TRANSITIONS: dict[str, list[str]] = {
    "open":          ["investigating", "resolved", "false_positive"],
    "investigating": ["resolved", "false_positive", "open"],
    "resolved":      [],   # terminal
    "false_positive": [],  # terminal
}


class AlertService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Fetch guard ───────────────────────────────────────────────────────────

    async def _get_alert_or_404(self, alert_id: UUID, user: User) -> Alert:
        result = await self.db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if not alert:
            raise NotFoundException(f"Alert {alert_id} not found")
        # Regular users can only view their own alerts (via account ownership).
        # Analysts and admins can view all.
        if user.role == "user":
            raise ForbiddenException("Users cannot manage alerts directly")
        return alert

    # ── List ──────────────────────────────────────────────────────────────────

    async def list_alerts(
        self, filters: AlertFilters, user: User
    ) -> AlertListResponse:
        query = select(Alert)

        # Analysts/admins see all; regular users are blocked at route level
        if filters.account_id:
            query = query.where(Alert.account_id == filters.account_id)
        if filters.severity:
            query = query.where(Alert.severity == filters.severity)
        if filters.status:
            query = query.where(Alert.status == filters.status)
        if filters.alert_type:
            query = query.where(Alert.alert_type == filters.alert_type)
        if filters.assigned_to:
            query = query.where(Alert.assigned_to == filters.assigned_to)
        if filters.date_from:
            query = query.where(Alert.created_at >= filters.date_from)
        if filters.date_to:
            query = query.where(Alert.created_at <= filters.date_to)

        # Count
        count_result = await self.db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total: int = count_result.scalar_one()

        # Sort
        sort_col = getattr(Alert, filters.sort_by)
        query = query.order_by(
            desc(sort_col) if filters.sort_order == "desc" else sort_col
        )

        # Paginate
        offset = (filters.page - 1) * filters.page_size
        result = await self.db.execute(query.offset(offset).limit(filters.page_size))
        alerts = result.scalars().all()

        return AlertListResponse(
            items=[AlertResponse.model_validate(a) for a in alerts],
            meta=AlertPaginationMeta(
                page=filters.page,
                page_size=filters.page_size,
                total=total,
                total_pages=ceil(total / filters.page_size) if total else 0,
            ),
        )

    # ── Get single ────────────────────────────────────────────────────────────

    async def get_by_id(self, alert_id: UUID, user: User) -> AlertResponse:
        alert = await self._get_alert_or_404(alert_id, user)
        return AlertResponse.model_validate(alert)

    # ── Update (status, notes, severity) ─────────────────────────────────────

    async def update(
        self, alert_id: UUID, payload: AlertUpdate, user: User
    ) -> AlertResponse:
        alert = await self._get_alert_or_404(alert_id, user)

        if payload.status is not None:
            allowed = _TRANSITIONS.get(alert.status, [])
            if payload.status not in allowed:
                raise UnprocessableException(
                    f"Cannot transition alert from '{alert.status}' to '{payload.status}'. "
                    f"Allowed: {allowed}"
                )
            alert.status = payload.status

        if payload.notes is not None:
            alert.notes = payload.notes
        if payload.severity is not None:
            alert.severity = payload.severity

        await self.db.flush()
        log.info("alert_updated", alert_id=str(alert_id), user_id=str(user.id))
        return AlertResponse.model_validate(alert)

    # ── Resolve ───────────────────────────────────────────────────────────────

    async def resolve(
        self, alert_id: UUID, payload: AlertResolveRequest, user: User
    ) -> AlertResponse:
        alert = await self._get_alert_or_404(alert_id, user)

        if alert.status in ("resolved", "false_positive"):
            raise UnprocessableException(
                f"Alert is already in terminal state '{alert.status}'"
            )

        alert.status = "resolved"
        alert.resolved_at = datetime.now(UTC)
        alert.resolution_reason = payload.resolution_reason
        if payload.notes:
            alert.notes = payload.notes

        await self.db.flush()
        log.info("alert_resolved", alert_id=str(alert_id), user_id=str(user.id))
        return AlertResponse.model_validate(alert)

    # ── Mark false positive ───────────────────────────────────────────────────

    async def mark_false_positive(
        self, alert_id: UUID, notes: str | None, user: User
    ) -> AlertResponse:
        alert = await self._get_alert_or_404(alert_id, user)

        if alert.status in ("resolved", "false_positive"):
            raise UnprocessableException(
                f"Alert is already in terminal state '{alert.status}'"
            )

        alert.status = "false_positive"
        alert.resolved_at = datetime.now(UTC)
        alert.resolution_reason = "false_positive"
        if notes:
            alert.notes = notes

        await self.db.flush()
        log.info("alert_false_positive", alert_id=str(alert_id), user_id=str(user.id))
        return AlertResponse.model_validate(alert)

    # ── Assign ────────────────────────────────────────────────────────────────

    async def assign(
        self, alert_id: UUID, payload: AlertAssignRequest, user: User
    ) -> AlertResponse:
        alert = await self._get_alert_or_404(alert_id, user)

        # Verify the target analyst exists
        analyst_result = await self.db.execute(
            select(User).where(
                User.id == payload.analyst_id,
                User.role.in_(["analyst", "admin"]),
                User.is_active.is_(True),
            )
        )
        analyst = analyst_result.scalar_one_or_none()
        if not analyst:
            raise NotFoundException(
                f"Active analyst/admin with id {payload.analyst_id} not found"
            )

        alert.assigned_to = payload.analyst_id
        alert.assigned_at = datetime.now(UTC)
        if alert.status == "open":
            alert.status = "investigating"

        await self.db.flush()
        log.info(
            "alert_assigned",
            alert_id=str(alert_id),
            analyst_id=str(payload.analyst_id),
        )
        return AlertResponse.model_validate(alert)

    # ── Stats ─────────────────────────────────────────────────────────────────

    async def get_stats(self, account_id: UUID | None, user: User) -> AlertStatsResponse:
        base = select(Alert)
        if account_id:
            base = base.where(Alert.account_id == account_id)

        total_result = await self.db.execute(
            select(func.count()).select_from(base.subquery())
        )
        total: int = total_result.scalar_one()

        # Severity breakdown
        sev_result = await self.db.execute(
            select(Alert.severity, func.count(Alert.id))
            .select_from(base.subquery())
            .group_by(Alert.severity)
        )
        by_severity = {s: c for s, c in sev_result.all()}

        # Status breakdown
        st_result = await self.db.execute(
            select(Alert.status, func.count(Alert.id))
            .select_from(base.subquery())
            .group_by(Alert.status)
        )
        by_status = {s: c for s, c in st_result.all()}

        # Type breakdown
        ty_result = await self.db.execute(
            select(Alert.alert_type, func.count(Alert.id))
            .select_from(base.subquery())
            .group_by(Alert.alert_type)
        )
        by_type = {t: c for t, c in ty_result.all()}

        # Average resolution time (hours) for resolved alerts
        avg_result = await self.db.execute(
            select(
                func.avg(
                    func.extract(
                        "epoch",
                        Alert.resolved_at - Alert.created_at,
                    )
                    / 3600
                )
            )
            .select_from(base.subquery())
            .where(Alert.resolved_at.isnot(None))
        )
        avg_hours = avg_result.scalar_one()

        return AlertStatsResponse(
            total=total,
            by_severity=by_severity,
            by_status=by_status,
            by_type=by_type,
            avg_resolution_hours=round(float(avg_hours), 2) if avg_hours else None,
        )
