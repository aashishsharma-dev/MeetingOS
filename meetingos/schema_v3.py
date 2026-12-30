"""Append one row per seller action. The first two revisions remain frozen."""

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    UniqueConstraint,
)

from .schema_v1 import document, text
from .schema_v2 import schema as previous

schema = MetaData()
for table in previous.sorted_tables:
    table.to_metadata(schema)

seller_events = Table(
    "seller_events",
    schema,
    Column("id", Integer, primary_key=True),
    text("case_id"),
    Column("opportunity_id", ForeignKey("opportunities.id"), nullable=False),
    text("field"),
    text("actor"),
    text("at"),
    text("action"),
    text("state"),
    text("context_id"),
    text("command_id"),
    Column("revision", Integer, nullable=False),
    Column("record_version", Integer, nullable=False),
    Column("snapshot", document, nullable=False),
    UniqueConstraint("case_id", "field", "revision"),
    UniqueConstraint("command_id"),
    CheckConstraint("revision > 0 AND record_version > 0"),
    CheckConstraint("action IN ('approve','reject','edit','clarify','reopen')"),
    CheckConstraint(
        "state IN ('approved','rejected','pending','question','unsupported','unchanged')"
    ),
)
