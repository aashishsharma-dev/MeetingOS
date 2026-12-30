"""Operation journal and a separate receiver-side commit record for the simulation."""

from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, MetaData, Table

from .schema_v1 import document, key, text
from .schema_v3 import schema as previous

schema = MetaData()
for existing in previous.sorted_tables:
    existing.to_metadata(schema)

operations = Table(
    "operations",
    schema,
    key(),
    text("case_id"),
    text("actor"),
    Column("opportunity_id", ForeignKey("opportunities.id"), nullable=False),
    text("status"),
    Column("attempt", Integer, nullable=False),
    Column("plan", document, nullable=False),
    Column("history", document, nullable=False),
    Column("receipt", document),
    CheckConstraint("status IN ('unknown','retryable','applied','blocked')"),
    CheckConstraint("attempt >= 1"),
    CheckConstraint("(status = 'applied') = (receipt IS NOT NULL)"),
)

# This table represents the remote service. A real Salesforce receiver would
# need its own unique constraint and transaction boundary inside Salesforce.
mock_commits = Table(
    "mock_commits",
    schema,
    key(),
    text("at"),
    text("receipt_id"),
    Column("task_id", ForeignKey("tasks.id"), unique=True),
    Column("after_version", Integer, nullable=False),
)
