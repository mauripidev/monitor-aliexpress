"""Separate USD monitoring from legacy BRL prices and targets."""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.create_table("exchange_rates",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("brl_per_usd", sa.Numeric(12, 6), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.clock_timestamp()),
        sa.CheckConstraint("brl_per_usd > 0 AND brl_per_usd < 1000000"))
    for table in ("products", "product_variants"):
        op.alter_column(table, "target_price", new_column_name="legacy_target_brl")
        op.add_column(table, sa.Column("target_price", sa.Numeric(18, 4)))
    op.add_column("alerts", sa.Column("currency", sa.String(3), nullable=False,
                                     server_default="BRL"))
    op.alter_column("alerts", "currency", server_default="USD")


def downgrade():
    op.drop_column("alerts", "currency")
    for table in ("products", "product_variants"):
        op.drop_column(table, "target_price")
        op.alter_column(table, "legacy_target_brl", new_column_name="target_price")
    op.drop_table("exchange_rates")
