from alembic import context

from app.core.config import configure_logging
from app.database.connection import make_engine


def migrate(connection):
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


configure_logging()
connection = context.config.attributes.get("connection")
if connection is None:
    with make_engine().connect() as conn:
        migrate(conn)
else:
    migrate(connection)
