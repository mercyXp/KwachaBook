"""statements, tax regimes, VAT threshold

Revision ID: 0002_statements_tax
Revises: 0001_initial
Create Date: 2026-12-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_statements_tax"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("tax_regime", sa.String(20), nullable=False, server_default="turnover"))
    op.add_column("tax_rates", sa.Column("regime", sa.String(20), nullable=False, server_default="turnover"))
    op.add_column("tax_periods", sa.Column("regime", sa.String(20), nullable=False, server_default="turnover"))
    op.create_table(
        "tax_settings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("vat_threshold_annual", sa.Numeric(14, 2), nullable=False),
        sa.Column("threshold_label", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "statement_imports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trader_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_statement_imports_trader", "statement_imports", ["trader_id"])
    op.create_table(
        "statement_lines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("import_id", sa.Uuid(), sa.ForeignKey("statement_imports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trader_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("external_ref", sa.String(80), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("narrative", sa.Text(), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("item", sa.String(160), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("parser", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("ledger_entry_id", sa.Uuid(), nullable=True),
        sa.Column("matched_entry_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_statement_lines_trader", "statement_lines", ["trader_id"])
    op.create_index("ix_statement_lines_import", "statement_lines", ["import_id"])
    op.create_index("ix_statement_lines_ref", "statement_lines", ["trader_id", "external_ref"])


def downgrade() -> None:
    op.drop_table("statement_lines")
    op.drop_table("statement_imports")
    op.drop_table("tax_settings")
    op.drop_column("tax_periods", "regime")
    op.drop_column("tax_rates", "regime")
    op.drop_column("users", "tax_regime")
