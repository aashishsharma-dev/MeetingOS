"""Field decisions with the versions and evidence seen by the seller."""

from alembic import op

from meetingos.schema_v3 import seller_events

revision = "0003_seller"
down_revision = "0002_matches"


def upgrade():
    seller_events.create(op.get_bind())


def downgrade():
    seller_events.drop(op.get_bind())
