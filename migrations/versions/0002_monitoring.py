import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    for name, default, choices in [
        ("priority", "normal", "'baixa','normal','alta','campanha'"),
        ("price_mode", "item", "'item','total'"),
        ("source", "unknown", "'unknown','demo','official'"),
    ]:
        op.add_column("products", sa.Column(name, sa.Text, nullable=False, server_default=default))
        op.create_check_constraint("ck_" + name, "products", f"{name} IN ({choices})")


def downgrade():
    for name in ("priority", "price_mode", "source"):
        op.drop_column("products", name)
