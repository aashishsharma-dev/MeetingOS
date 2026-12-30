"""Mock Salesforce reads and one narrow, version-checked write."""

import json
from dataclasses import dataclass

from sqlalchemy import Connection, func, select, update

from . import schema_v1 as s
from .domain import Account, Blocked, Change, Contact, Meeting, Metadata, Opportunity
from .planning import FIELDS


@dataclass(frozen=True)
class Context:
    account: str
    contact: str
    record: Opportunity
    metadata: dict[str, Metadata]


def identify(conn: Connection, email: str) -> tuple[Contact, Account]:
    """Never choose the first row if normalized CRM addresses collide."""
    rows = (
        conn.execute(
            select(s.contacts)
            .where(func.lower(func.trim(s.contacts.c.email)) == email.strip().lower())
            .order_by(s.contacts.c.id)
            .limit(2)
            .with_for_update()
        )
        .mappings()
        .all()
    )
    if len(rows) != 1:
        raise Blocked("No unique participant match. Confirm the customer.")
    contact = Contact.model_validate(dict(rows[0]))
    row = (
        conn.execute(
            select(s.accounts).where(s.accounts.c.id == contact.account_id).with_for_update()
        )
        .mappings()
        .one()
    )
    return contact, Account.model_validate(dict(row))


def related_deals(
    conn: Connection, contact: Contact, target: str | None = None
) -> list[Opportunity]:
    """The two lookups must agree. Apply a trusted explicit ID before considering eligibility."""
    query = select(s.opportunities).where(
        s.opportunities.c.account_id == contact.account_id,
        s.opportunities.c.contact_id == contact.id,
    )
    if target is not None:
        query = query.where(s.opportunities.c.id == target)
    rows = conn.execute(query.order_by(s.opportunities.c.id).with_for_update()).mappings()
    return [Opportunity.model_validate_json(json.dumps(dict(row))) for row in rows]


def describe(conn: Connection) -> dict[str, Metadata]:
    fields = conn.execute(select(s.metadata).order_by(s.metadata.c.field).with_for_update())
    return {r["field"]: Metadata.model_validate(dict(r)) for r in fields.mappings()}


@dataclass(frozen=True)
class Scope:
    """Only reuse these locked records inside the transaction that read them."""

    contact: Contact
    account: Account
    records: list[Opportunity]
    metadata: dict[str, Metadata]


def read_scope(conn: Connection, meeting: Meeting) -> Scope:
    contact, account = identify(conn, meeting.contact_email)
    return Scope(
        contact, account, related_deals(conn, contact, meeting.opportunity_id), describe(conn)
    )


def resolve(conn: Connection, meeting: Meeting) -> Context:
    """The original approval workflow still requires a trusted explicit deal link."""
    contact, account = identify(conn, meeting.contact_email)
    if not meeting.opportunity_id:
        raise Blocked("Confirm the opportunity. An email alone cannot identify the deal.")
    rows = related_deals(conn, contact, meeting.opportunity_id)
    if len(rows) != 1:
        raise Blocked("The contact and opportunity do not match.")
    return Context(
        account=account.name, contact=contact.name, record=rows[0], metadata=describe(conn)
    )


def apply_mock_update(conn: Connection, record: Opportunity, approved: list[Change]) -> None:
    """Caller owns the transaction. The version test must be inside the UPDATE."""
    opp = s.opportunities.c
    statement = update(s.opportunities).where(
        opp.id == record.id,
        opp.version == record.version,
        opp.writable.is_(True),
        opp.stage == record.stage,
        opp.currency == record.currency,
    )
    values = {}
    if not approved:
        raise Blocked("No approved changes.")
    for change in approved:
        if (change.source_record, change.record_version) != (record.id, record.version):
            raise Blocked("The approved target has changed.")
        column = FIELDS[change.field][0]
        statement = statement.where(opp[column] == change.original)
        values[column] = change.proposed
    result = conn.execute(statement.values(**values, version=record.version + 1))
    if result.rowcount != 1:
        raise Blocked("The opportunity changed. Nothing was applied.")
