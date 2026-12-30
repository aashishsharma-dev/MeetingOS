"""The app supplies the exact same connection used for its local demo."""

from alembic import context

from meetingos.schema_v5 import schema
from meetingos.storage import local_engine


def migrate(connection):
    context.configure(connection=connection, target_metadata=schema)
    with context.begin_transaction():
        context.run_migrations()


if "connection" in context.config.attributes:
    migrate(context.config.attributes["connection"])
else:
    engine = local_engine()
    with engine.begin() as connection:
        migrate(connection)
    engine.dispose()
