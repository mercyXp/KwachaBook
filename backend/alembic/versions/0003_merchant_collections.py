"""merchant wallets and inbound collections

Revision ID: 0003_merchant_collections
Revises: 0002_statements_tax
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_merchant_collections"
down_revision: Union[str, None] = "0002_statements_tax"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ledger_entries", sa.Column("channel", sa.String(20), nullable=True))
    op.add_column("ledger_entries", sa.Column("payer_ref", sa.String(80), nullable=True))
    op.add_column("ledger_entries", sa.Column("verified", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column(
        "ledger_entries",
        sa.Column("payment_simulated", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.create_table(
        "merchant_wallets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trader_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("wallet_number", sa.String(20), nullable=False),
        sa.Column("label", sa.String(80), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("provider", "wallet_number", name="uq_merchant_wallet"),
    )
    op.create_index("ix_merchant_wallets_trader", "merchant_wallets", ["trader_id"])
    op.create_table(
        "inbound_payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trader_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("provider_name", sa.String(64), nullable=False),
        sa.Column("provider_txn_id", sa.String(80), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="ZMW"),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("payer_reference", sa.String(80), nullable=False),
        sa.Column("payer_msisdn", sa.String(20), nullable=True),
        sa.Column("merchant_wallet", sa.String(20), nullable=False),
        sa.Column("narrative", sa.String(160), nullable=False, server_default=""),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("simulated", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("dedupe_against", sa.String(20), nullable=True),
        sa.Column("ledger_entry_id", sa.Uuid(), nullable=True),
        sa.Column("matched_entry_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("provider", "provider_txn_id", name="uq_inbound_provider_txn"),
    )
    op.create_index("ix_inbound_payments_trader", "inbound_payments", ["trader_id"])
    op.create_index("ix_inbound_payments_day", "inbound_payments", ["occurred_on"])


def downgrade() -> None:
    op.drop_table("inbound_payments")
    op.drop_table("merchant_wallets")
    op.drop_column("ledger_entries", "payment_simulated")
    op.drop_column("ledger_entries", "verified")
    op.drop_column("ledger_entries", "payer_ref")
    op.drop_column("ledger_entries", "channel")
