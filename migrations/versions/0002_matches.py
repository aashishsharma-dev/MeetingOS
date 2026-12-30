"""Local clarification and seller confirmation events, independent of CRM approvals."""

from alembic import op

from meetingos.schema_v2 import match_events

revision = "0002_matches"
down_revision = "0001_demo"


def upgrade():
    match_events.create(op.get_bind())


def downgrade():
    match_events.drop(op.get_bind())
