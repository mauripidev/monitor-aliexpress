"""Initial PostgreSQL schema."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None


def pk():
    return sa.Column("id", sa.BigInteger, primary_key=True)


def money(name):
    return sa.Column(name, sa.Numeric(18, 4))


def timestamp(name):
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False,
                     server_default=sa.func.now())


def product():
    return sa.Column("product_id", sa.BigInteger, sa.ForeignKey("products.id"), nullable=False)


def variant():
    return (sa.Column("variant_id", sa.BigInteger),
            sa.ForeignKeyConstraint(["product_id", "variant_id"],
                                    ["product_variants.product_id", "product_variants.id"]))


def upgrade():
    c = sa.Column
    op.create_table("products", pk(),
        c("external_id", sa.Text, nullable=False, unique=True),
        c("title", sa.Text), c("url", sa.Text), c("image_url", sa.Text),
        c("store_id", sa.Text), c("category_id", sa.Text), money("target_price"),
        c("active", sa.Boolean, nullable=False, server_default=sa.true()),
        timestamp("created_at"))
    op.create_table("product_variants", pk(), product(),
        c("sku_id", sa.Text, nullable=False), c("attributes", JSONB),
        c("active", sa.Boolean, nullable=False, server_default=sa.true()),
        money("target_price"), sa.UniqueConstraint("product_id", "sku_id"),
        sa.UniqueConstraint("product_id", "id"))
    op.create_table("collection_logs", c("cycle_id", sa.Uuid, primary_key=True),
        timestamp("started_at"), c("duration_ms", sa.BigInteger),
        c("status", sa.Text, nullable=False), c("attempts", sa.Integer, nullable=False),
        c("sanitized_error", sa.Text))
    series = ["product_id", "variant_id", "country", "currency", "offer_type"]
    op.create_table("price_history", pk(), product(), *variant(),
        c("country", sa.String(2), nullable=False),
        c("currency", sa.String(3), nullable=False),
        c("offer_type", sa.Text, nullable=False),
        money("original_price"), money("sale_price"), money("shipping_price"),
        money("tax_amount"), money("total_price"), c("available", sa.Boolean),
        timestamp("collected_at"),
        c("cycle_id", sa.Uuid, sa.ForeignKey("collection_logs.cycle_id"), nullable=False),
        sa.UniqueConstraint(*series, "cycle_id", name="uq_series_cycle",
                            postgresql_nulls_not_distinct=True))
    op.create_index("ix_series_time", "price_history", [*series, "collected_at"])
    op.create_table("alerts", pk(), product(), *variant(),
        c("alert_type", sa.Text, nullable=False), money("previous_price"),
        money("current_price"), money("reference_price"),
        c("discount_percentage", sa.Numeric(9, 4)),
        c("sent_at", sa.DateTime(timezone=True)), c("status", sa.Text, nullable=False),
        c("dedup_key", sa.Text, unique=True, nullable=False))


def downgrade():
    for table in ("alerts", "price_history", "collection_logs", "product_variants", "products"):
        op.drop_table(table)
