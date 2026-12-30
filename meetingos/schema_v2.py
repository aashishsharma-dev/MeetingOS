"""Revision 2. Copy v1 table definitions so running v1 never creates v2 tables."""

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
)

from .schema_v1 import document
from .schema_v1 import schema as original

schema = MetaData()
for existing in original.sorted_tables:
    existing.to_metadata(schema)

match_events = Table(
    "match_events",
    schema,
    Column("id", Integer, primary_key=True),
    Column("meeting_id", ForeignKey("meetings.id"), nullable=False),
    Column("context_id", String, nullable=False),
    Column("kind", String, nullable=False),
    Column("actor", String, nullable=False),
    Column("at", String, nullable=False),
    Column("opportunity_id", ForeignKey("opportunities.id")),
    Column("record_version", Integer),
    Column("reason", String, nullable=False),
    Column("evidence", document, nullable=False),
    UniqueConstraint("meeting_id", "context_id", "kind"),
    CheckConstraint(
        "(kind = 'clarified' AND opportunity_id IS NULL AND record_version IS NULL) OR "
        "(kind = 'confirmed' AND opportunity_id IS NOT NULL AND record_version IS NOT NULL)"
    ),
)
