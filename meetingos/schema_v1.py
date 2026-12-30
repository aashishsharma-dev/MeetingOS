"""Frozen v1 schema shared by the first migration and SQLAlchemy Core queries.

Never edit an applied schema. Make future revisions additive and keep this file
available to reproduce the original database from an empty directory.
"""

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB

schema = MetaData()
document = JSON().with_variant(JSONB, "postgresql")


def key() -> Column:
    return Column("id", String, primary_key=True)


def text(name: str) -> Column:
    return Column(name, String, nullable=False)


accounts = Table("accounts", schema, key(), text("name"), text("domain"))
contacts = Table(
    "contacts",
    schema,
    key(),
    Column("account_id", ForeignKey("accounts.id"), nullable=False),
    text("name"),
    Column("email", String, nullable=False, unique=True),
    UniqueConstraint("account_id", "id"),
)
opportunities = Table(
    "opportunities",
    schema,
    key(),
    text("account_id"),
    text("contact_id"),
    text("name"),
    Column("amount", Integer, nullable=False),
    text("currency"),
    text("close_date"),
    Column("budget_confirmed", Boolean, nullable=False),
    text("stage"),
    text("owner"),
    Column("version", Integer, nullable=False),
    Column("writable", Boolean, nullable=False),
    ForeignKeyConstraint(["account_id", "contact_id"], ["contacts.account_id", "contacts.id"]),
    CheckConstraint("amount >= 0 AND version >= 1 AND length(currency) = 3"),
)
tasks = Table(
    "tasks",
    schema,
    key(),
    Column("opportunity_id", ForeignKey("opportunities.id"), nullable=False),
    text("subject"),
    text("due_date"),
    text("status"),
    CheckConstraint("status IN ('Open','Completed')"),
)
metadata = Table(
    "field_metadata",
    schema,
    Column("field", String, primary_key=True),
    text("label"),
    text("type"),
    Column("updateable", Boolean, nullable=False),
    Column("required", Boolean, nullable=False),
    Column("picklist", document, nullable=False),
)
meetings = Table(
    "meetings",
    schema,
    key(),
    text("title"),
    text("date"),
    text("timezone"),
    text("contact_email"),
    Column("opportunity_id", ForeignKey("opportunities.id")),
    Column("lines", document, nullable=False),
)
reviews = Table(
    "reviews",
    schema,
    key(),
    Column("meeting_id", ForeignKey("meetings.id"), nullable=False, unique=True),
    Column("opportunity_id", ForeignKey("opportunities.id"), nullable=False),
    Column("record_version", Integer, nullable=False),
    text("status"),
    Column("changes", document, nullable=False),
    Column("snapshot", document, nullable=False),
    CheckConstraint("status IN ('pending','approved','rejected','executed')"),
)
decisions = Table(
    "decisions",
    schema,
    Column("review_id", ForeignKey("reviews.id"), primary_key=True),
    text("actor"),
    text("at"),
    text("outcome"),
    Column("fields", document, nullable=False),
    Column("reason", String),
    text("fingerprint"),
    CheckConstraint("outcome IN ('approved','rejected')"),
)
receipts = Table(
    "receipts",
    schema,
    key(),
    Column("review_id", ForeignKey("reviews.id"), nullable=False, unique=True),
    Column("result", document, nullable=False),
    text("fingerprint"),
    text("applied_at"),
    Column("version_before", Integer, nullable=False),
    Column("version_after", Integer, nullable=False),
    CheckConstraint("version_after = version_before + 1"),
)
events = Table(
    "events",
    schema,
    Column("id", Integer, primary_key=True),
    Column("review_id", ForeignKey("reviews.id"), nullable=False, index=True),
    text("actor"),
    text("kind"),
    text("at"),
)
