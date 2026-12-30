"""Personal follow-up completion is independent of CRM tasks and approvals."""

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, MetaData, String, Table

from .schema_v1 import text
from .schema_v4 import schema as previous

schema = MetaData()
for existing in previous.sorted_tables:
    existing.to_metadata(schema)

completed_followups = Table(
    "completed_followups",
    schema,
    Column("actor", String, primary_key=True),
    Column("case_id", ForeignKey("meetings.id"), primary_key=True),
    Column("line", Integer, primary_key=True),
    text("at"),
    CheckConstraint("line > 0"),
)
