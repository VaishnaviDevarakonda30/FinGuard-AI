"""initial_schema

Revision ID: 0001
Revises:
Create Date: 2026-01-01 00:00:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── users ────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255)),
        sa.Column("phone_number", sa.String(30)),
        sa.Column("role", sa.String(50), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_verified", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("mfa_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("mfa_secret", sa.String(64)),
        sa.Column("refresh_token_hash", sa.Text),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        sa.Column("password_changed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # ── accounts ─────────────────────────────────────────────────────────────
    op.create_table(
        "accounts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("institution", sa.String(255), nullable=False),
        sa.Column("account_number_encrypted", sa.String(512), nullable=False),
        sa.Column("account_type", sa.String(50), nullable=False, server_default="checking"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("risk_score", sa.Numeric(5, 4)),
        sa.Column("risk_level", sa.String(20)),
        sa.Column("external_account_id", sa.String(255)),
        sa.Column("is_linked", sa.Boolean, server_default="false"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_accounts_user_id", "accounts", ["user_id"])
    op.create_index("ix_accounts_external_account_id", "accounts", ["external_account_id"])

    # ── transactions ──────────────────────────────────────────────────────────
    op.create_table(
        "transactions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("description", sa.Text),
        sa.Column("merchant_name", sa.String(255)),
        sa.Column("merchant_mcc", sa.String(10)),
        sa.Column("merchant_category", sa.String(100)),
        sa.Column("counterparty_name", sa.String(255)),
        sa.Column("counterparty_account", sa.String(255)),
        sa.Column("location_lat", sa.Numeric(9, 6)),
        sa.Column("location_lon", sa.Numeric(9, 6)),
        sa.Column("location_city", sa.String(100)),
        sa.Column("location_country", sa.String(2)),
        sa.Column("channel", sa.String(50), nullable=False, server_default="unknown"),
        sa.Column("status", sa.String(50), nullable=False, server_default="completed"),
        sa.Column("transaction_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fraud_score", sa.Numeric(5, 4)),
        sa.Column("risk_level", sa.String(20)),
        sa.Column("is_flagged", sa.Boolean, server_default="false"),
        sa.Column("model_version", sa.String(50)),
        sa.Column("scored_at", sa.DateTime(timezone=True)),
        sa.Column("is_fraud", sa.Boolean),
        sa.Column("reviewed_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("external_id", sa.String(255), unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_transactions_account_id", "transactions", ["account_id"])
    op.create_index("ix_transactions_transaction_at", "transactions", ["transaction_at"])
    op.create_index("ix_transactions_status", "transactions", ["status"])
    op.create_index("ix_transactions_is_flagged", "transactions", ["is_flagged"])
    op.create_index("ix_transactions_fraud_score", "transactions", ["fraud_score"])
    op.create_index("ix_transactions_external_id", "transactions", ["external_id"])

    # ── alerts ────────────────────────────────────────────────────────────────
    op.create_table(
        "alerts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("transaction_id", UUID(as_uuid=True), sa.ForeignKey("transactions.id", ondelete="SET NULL")),
        sa.Column("account_id", UUID(as_uuid=True), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("alert_type", sa.String(50), nullable=False, server_default="fraud"),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("assigned_to", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("assigned_at", sa.DateTime(timezone=True)),
        sa.Column("rule_triggered", sa.String(255)),
        sa.Column("ml_score", sa.Numeric(5, 4)),
        sa.Column("model_version", sa.String(50)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("resolution_reason", sa.String(255)),
        sa.Column("notes", sa.Text),
        sa.Column("notified_email", sa.Boolean, server_default="false"),
        sa.Column("notified_sms", sa.Boolean, server_default="false"),
        sa.Column("notified_push", sa.Boolean, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_alerts_transaction_id", "alerts", ["transaction_id"])
    op.create_index("ix_alerts_account_id", "alerts", ["account_id"])
    op.create_index("ix_alerts_severity", "alerts", ["severity"])
    op.create_index("ix_alerts_status", "alerts", ["status"])
    op.create_index("ix_alerts_assigned_to", "alerts", ["assigned_to"])

    # ── risk_score_history ────────────────────────────────────────────────────
    op.create_table(
        "risk_score_history",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", UUID(as_uuid=True), nullable=False),
        sa.Column("score", sa.Numeric(5, 4), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("model_id", sa.String(100)),
        sa.Column("model_version", sa.String(50)),
        sa.Column("scored_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_risk_score_history_entity_type", "risk_score_history", ["entity_type"])
    op.create_index("ix_risk_score_history_entity_id", "risk_score_history", ["entity_id"])
    op.create_index("ix_risk_score_history_scored_at", "risk_score_history", ["scored_at"])


def downgrade() -> None:
    op.drop_table("risk_score_history")
    op.drop_table("alerts")
    op.drop_table("transactions")
    op.drop_table("accounts")
    op.drop_table("users")
