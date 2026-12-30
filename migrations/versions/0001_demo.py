"""Initial synthetic CRM, immutable decisions and execution receipts."""

from alembic import op

from meetingos.schema_v1 import schema

revision = "0001_demo"
down_revision = None


def upgrade():
    schema.create_all(op.get_bind(), checkfirst=False)


def downgrade():
    schema.drop_all(op.get_bind(), checkfirst=False)
