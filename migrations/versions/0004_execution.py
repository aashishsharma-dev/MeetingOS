"""Persist dispatch intent separately from the simulated Salesforce commit."""

from alembic import op

from meetingos.schema_v4 import mock_commits, operations

revision = "0004_execution"
down_revision = "0003_seller"


def upgrade():
    operations.create(op.get_bind())
    mock_commits.create(op.get_bind())


def downgrade():
    mock_commits.drop(op.get_bind())
    operations.drop(op.get_bind())
