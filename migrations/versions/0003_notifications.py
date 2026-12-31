import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table("alert_state",
        sa.Column("series", sa.Text, primary_key=True),
        sa.Column("last_id", sa.BigInteger, nullable=False),
        sa.Column("conditions", sa.Text, nullable=False))
    op.add_column("alerts", sa.Column("series", sa.Text))
    op.add_column("alerts", sa.Column("message", sa.Text))
    op.add_column("alerts", sa.Column("created_at", sa.DateTime(timezone=True),
                                     nullable=False, server_default=sa.func.now()))
    op.add_column("alerts", sa.Column("retry_at", sa.DateTime(timezone=True)))
    op.create_table("alert_attempts",
        sa.Column("alert_id", sa.BigInteger, sa.ForeignKey("alerts.id"), primary_key=True),
        sa.Column("attempt", sa.Integer, primary_key=True),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))


def downgrade():
    op.drop_table("alert_attempts")
    for name in ("series", "message", "created_at", "retry_at"):
        op.drop_column("alerts", name)
    op.drop_table("alert_state")
