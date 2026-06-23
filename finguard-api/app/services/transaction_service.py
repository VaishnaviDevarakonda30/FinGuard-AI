"""
TransactionService — business logic for transaction CRUD, filtering,
summary analytics, CSV/PDF export, and feedback ingestion.
"""

import csv
import io
from datetime import UTC, datetime
from decimal import Decimal
from math import ceil
from uuid import UUID

import structlog
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException, UnprocessableException
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import (
    PaginationMeta,
    TransactionCreate,
    TransactionFilters,
    TransactionListResponse,
    TransactionResponse,
    TransactionSummary,
    TransactionUpdate,
)

log = structlog.get_logger(__name__)


class TransactionService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Ownership guard ───────────────────────────────────────────────────────

    async def _get_account_or_403(self, account_id: UUID, user: User) -> Account:
        """Return the account if it belongs to the user (or user is admin/analyst)."""
        result = await self.db.execute(
            select(Account).where(Account.id == account_id)
        )
        account = result.scalar_one_or_none()
        if not account:
            raise NotFoundException(f"Account {account_id} not found")
        if user.role not in ("admin", "analyst") and account.user_id != user.id:
            raise ForbiddenException("You do not own this account")
        return account

    async def _get_transaction_or_404(self, tx_id: UUID, user: User) -> Transaction:
        result = await self.db.execute(
            select(Transaction)
            .join(Account, Transaction.account_id == Account.id)
            .where(Transaction.id == tx_id)
        )
        tx = result.scalar_one_or_none()
        if not tx:
            raise NotFoundException(f"Transaction {tx_id} not found")
        # Enforce ownership
        acct_result = await self.db.execute(
            select(Account).where(Account.id == tx.account_id)
        )
        account = acct_result.scalar_one_or_none()
        if user.role not in ("admin", "analyst") and (
            account is None or account.user_id != user.id
        ):
            raise ForbiddenException("You do not own this transaction")
        return tx

    # ── Create ────────────────────────────────────────────────────────────────

    async def create(self, payload: TransactionCreate, user: User) -> TransactionResponse:
        await self._get_account_or_403(payload.account_id, user)

        tx = Transaction(
            account_id=payload.account_id,
            amount=payload.amount,
            currency=payload.currency,
            description=payload.description,
            merchant_name=payload.merchant_name,
            merchant_mcc=payload.merchant_mcc,
            merchant_category=payload.merchant_category,
            counterparty_name=payload.counterparty_name,
            counterparty_account=payload.counterparty_account,
            location_lat=payload.location.lat if payload.location else None,
            location_lon=payload.location.lon if payload.location else None,
            location_city=payload.location.city if payload.location else None,
            location_country=payload.location.country if payload.location else None,
            channel=payload.channel,
            status=payload.status,
            transaction_at=payload.transaction_at,
            external_id=payload.external_id,
        )
        self.db.add(tx)
        await self.db.flush()

        log.info("transaction_created", tx_id=str(tx.id), account_id=str(tx.account_id))
        return TransactionResponse.model_validate(tx)

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get_by_id(self, tx_id: UUID, user: User) -> TransactionResponse:
        tx = await self._get_transaction_or_404(tx_id, user)
        return TransactionResponse.model_validate(tx)

    # ── List with filters ─────────────────────────────────────────────────────

    async def list_transactions(
        self, filters: TransactionFilters, user: User
    ) -> TransactionListResponse:
        query = (
            select(Transaction)
            .join(Account, Transaction.account_id == Account.id)
        )

        # Scope non-admin/analyst users to their own accounts only
        if user.role not in ("admin", "analyst"):
            query = query.where(Account.user_id == user.id)

        # Apply filters
        if filters.account_id:
            query = query.where(Transaction.account_id == filters.account_id)
        if filters.status:
            query = query.where(Transaction.status == filters.status)
        if filters.channel:
            query = query.where(Transaction.channel == filters.channel)
        if filters.risk_level:
            query = query.where(Transaction.risk_level == filters.risk_level)
        if filters.is_flagged is not None:
            query = query.where(Transaction.is_flagged == filters.is_flagged)
        if filters.min_amount is not None:
            query = query.where(Transaction.amount >= filters.min_amount)
        if filters.max_amount is not None:
            query = query.where(Transaction.amount <= filters.max_amount)
        if filters.merchant_name:
            query = query.where(
                Transaction.merchant_name.ilike(f"%{filters.merchant_name}%")
            )
        if filters.date_from:
            query = query.where(Transaction.transaction_at >= filters.date_from)
        if filters.date_to:
            query = query.where(Transaction.transaction_at <= filters.date_to)

        # Count total (before pagination)
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total: int = total_result.scalar_one()

        # Sorting
        sort_col = getattr(Transaction, filters.sort_by)
        query = query.order_by(
            desc(sort_col) if filters.sort_order == "desc" else sort_col
        )

        # Pagination
        offset = (filters.page - 1) * filters.page_size
        query = query.offset(offset).limit(filters.page_size)

        result = await self.db.execute(query)
        txs = result.scalars().all()

        return TransactionListResponse(
            items=[TransactionResponse.model_validate(tx) for tx in txs],
            meta=PaginationMeta(
                page=filters.page,
                page_size=filters.page_size,
                total=total,
                total_pages=ceil(total / filters.page_size) if total > 0 else 0,
            ),
        )

    # ── Update ────────────────────────────────────────────────────────────────

    async def update(
        self, tx_id: UUID, payload: TransactionUpdate, user: User
    ) -> TransactionResponse:
        tx = await self._get_transaction_or_404(tx_id, user)

        if tx.status in ("completed", "reversed") and payload.status is not None:
            raise UnprocessableException(
                f"Cannot change status of a '{tx.status}' transaction"
            )

        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(tx, field, value)

        await self.db.flush()
        log.info("transaction_updated", tx_id=str(tx_id))
        return TransactionResponse.model_validate(tx)

    # ── Feedback (ground-truth label for ML) ──────────────────────────────────

    async def submit_feedback(
        self, tx_id: UUID, is_fraud: bool, notes: str | None, reviewer: User
    ) -> TransactionResponse:
        if reviewer.role not in ("analyst", "admin"):
            raise ForbiddenException("Only analysts and admins can submit feedback")

        tx = await self._get_transaction_or_404(tx_id, reviewer)
        tx.is_fraud = is_fraud
        tx.reviewed_by = reviewer.id
        tx.reviewed_at = datetime.now(UTC)

        await self.db.flush()
        log.info(
            "transaction_feedback",
            tx_id=str(tx_id),
            is_fraud=is_fraud,
            reviewer=str(reviewer.id),
        )
        return TransactionResponse.model_validate(tx)

    # ── Summary analytics ─────────────────────────────────────────────────────

    async def get_summary(self, account_id: UUID | None, user: User) -> TransactionSummary:
        base = (
            select(Transaction)
            .join(Account, Transaction.account_id == Account.id)
        )
        if user.role not in ("admin", "analyst"):
            base = base.where(Account.user_id == user.id)
        if account_id:
            base = base.where(Transaction.account_id == account_id)

        # Aggregate query
        agg_result = await self.db.execute(
            select(
                func.count(Transaction.id).label("total_count"),
                func.coalesce(func.sum(Transaction.amount), 0).label("total_amount"),
                func.count(Transaction.id)
                .filter(Transaction.is_flagged.is_(True))
                .label("flagged_count"),
                func.coalesce(
                    func.sum(Transaction.amount).filter(Transaction.is_flagged.is_(True)),
                    0,
                ).label("flagged_amount"),
                func.avg(Transaction.fraud_score).label("avg_fraud_score"),
            ).select_from(base.subquery())
        )
        row = agg_result.one()

        # Channel breakdown
        ch_result = await self.db.execute(
            select(Transaction.channel, func.count(Transaction.id))
            .select_from(base.subquery())
            .group_by(Transaction.channel)
        )
        by_channel = {ch: cnt for ch, cnt in ch_result.all()}

        # Risk level breakdown
        rl_result = await self.db.execute(
            select(Transaction.risk_level, func.count(Transaction.id))
            .select_from(base.subquery())
            .group_by(Transaction.risk_level)
        )
        by_risk_level = {rl or "unscored": cnt for rl, cnt in rl_result.all()}

        # Status breakdown
        st_result = await self.db.execute(
            select(Transaction.status, func.count(Transaction.id))
            .select_from(base.subquery())
            .group_by(Transaction.status)
        )
        by_status = {st: cnt for st, cnt in st_result.all()}

        return TransactionSummary(
            total_count=row.total_count,
            total_amount=Decimal(str(row.total_amount)),
            flagged_count=row.flagged_count,
            flagged_amount=Decimal(str(row.flagged_amount)),
            avg_fraud_score=float(row.avg_fraud_score) if row.avg_fraud_score else None,
            by_channel=by_channel,
            by_risk_level=by_risk_level,
            by_status=by_status,
        )

    # ── CSV Export ────────────────────────────────────────────────────────────

    async def export_csv(self, filters: TransactionFilters, user: User) -> bytes:
        # Re-use list logic but fetch all (cap at 10_000 rows)
        filters.page_size = 10_000
        filters.page = 1
        result = await self.list_transactions(filters, user)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "id", "account_id", "amount", "currency", "merchant_name",
            "channel", "status", "risk_level", "fraud_score", "is_flagged",
            "transaction_at", "created_at",
        ])
        for tx in result.items:
            writer.writerow([
                str(tx.id), str(tx.account_id), tx.amount, tx.currency,
                tx.merchant_name or "", tx.channel, tx.status,
                tx.risk_level or "", tx.fraud_score or "",
                tx.is_flagged, tx.transaction_at.isoformat(), tx.created_at.isoformat(),
            ])
        return output.getvalue().encode()

    # ── PDF Export ────────────────────────────────────────────────────────────

    async def export_pdf(self, filters: TransactionFilters, user: User) -> bytes:
        filters.page_size = 500
        filters.page = 1
        result = await self.list_transactions(filters, user)

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=0.5 * inch, leftMargin=0.5 * inch)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph("FinGuard AI — Transaction Report", styles["Title"]))
        elements.append(Paragraph(
            f"Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} | "
            f"Total records: {result.meta.total}",
            styles["Normal"],
        ))
        elements.append(Spacer(1, 0.2 * inch))

        headers = ["Date", "Merchant", "Amount", "Channel", "Status", "Risk", "Score"]
        table_data = [headers]
        for tx in result.items:
            table_data.append([
                tx.transaction_at.strftime("%Y-%m-%d"),
                (tx.merchant_name or "—")[:30],
                f"{tx.currency} {tx.amount:,.2f}",
                tx.channel,
                tx.status,
                tx.risk_level or "—",
                f"{tx.fraud_score:.3f}" if tx.fraud_score is not None else "—",
            ])

        tbl = Table(table_data, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f4f8")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("ALIGN", (2, 1), (2, -1), "RIGHT"),
        ]))
        elements.append(tbl)

        doc.build(elements)
        return buf.getvalue()
