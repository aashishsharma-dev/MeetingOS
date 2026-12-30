"""One completion per seller, saved meeting and source line."""

from alembic import op

from meetingos.schema_v5 import completed_followups

revision = "0005_followups"
down_revision = "0004_execution"


def upgrade():
    completed_followups.create(op.get_bind())


def downgrade():
    completed_followups.drop(op.get_bind())
