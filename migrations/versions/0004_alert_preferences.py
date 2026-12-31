import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.add_column("products", sa.Column("alerts_enabled", sa.Boolean,
                                      nullable=False, server_default=sa.true()))


def downgrade():
    op.drop_column("products", "alerts_enabled")
