"""Saved synthetic transcripts. Matching evidence stays separate from the raw meeting."""

import re
from datetime import date, timedelta

from pydantic import Field, ValidationError, field_validator
from sqlalchemy import Connection, Engine, exists, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import NoResultFound

from .domain import Blocked, Contract, Line, Meeting
from .extraction.contracts import Analysis, Transcript
from .matching import Confirm, Match, analyze_meeting, inspect_match
from .schema_v1 import contacts, meetings
from .schema_v2 import match_events
from .schema_v4 import operations
from .workflow import ACTOR, fingerprint, meeting_for_update


class Intake(Transcript):
    title: str = Field(max_length=90)
    contact_email: str = Field(max_length=140)

    @field_validator("title", "contact_email")
    @classmethod
    def clean(cls, value):
        if not value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError("Use a nonempty, single line.")
        return value.strip()

    @field_validator("contact_email")
    @classmethod
    def synthetic(cls, value):
        if not re.fullmatch(r"[a-z0-9._+-]+@[a-z0-9.-]+[.]example", value.lower()):
            raise ValueError("Use a synthetic .example address.")
        return value.lower()

    @field_validator("date")
    @classmethod
    def safe_deadline(cls, value):
        if date.fromisoformat(value) > date.max - timedelta(days=7):
            raise ValueError("Leave room for the reminder.")
        return value


class IntakeResult(Contract):
    id: str
    title: str
    date: str
    target: str | None
    match: Match | None = None
    analysis: Analysis | None = None


def identity(meeting: Meeting) -> str:
    # Renaming an upload must never bypass duplicate protection.
    source = meeting.model_dump(mode="json", exclude={"id", "title", "opportunity_id"})
    return "N" + fingerprint("intake-v1", ACTOR, source)[:32]


def as_meeting(body: Intake) -> Meeting:
    meeting = Meeting(
        id="new",
        title=body.title,
        date=date.fromisoformat(body.date),
        timezone=body.timezone,
        contact_email=body.contact_email,
        opportunity_id=None,
        lines=[Line(speaker=t.speaker, text=t.text) for t in body.turns],
    )
    return meeting.model_copy(update={"id": identity(meeting)})


def load(conn: Connection, key: str) -> Meeting:
    if not re.fullmatch("N[0-9a-f]{32}", key):
        raise Blocked("Unknown saved transcript.", 404)
    try:
        meeting = meeting_for_update(conn, key)
    except NoResultFound:
        raise Blocked("Unknown saved transcript.", 404) from None
    if identity(meeting) != key or meeting.opportunity_id:
        raise Blocked("The saved source changed. Start a fresh review.")
    return meeting


def binding(conn: Connection, key: str):
    return (
        conn.execute(
            select(match_events)
            .where(
                match_events.c.meeting_id == key,
                match_events.c.actor == ACTOR,
                match_events.c.kind == "confirmed",
            )
            .with_for_update()
        )
        .mappings()
        .one_or_none()
    )


def linked(conn: Connection, key: str):
    """Use the seller's audited choice, never a target supplied by the transcript."""
    meeting = load(conn, key)
    choice = binding(conn, key)
    if not choice:
        raise Blocked("Confirm the opportunity before reviewing changes.")
    evidence = choice["evidence"]
    target = choice["opportunity_id"]
    record = next(c for c in evidence["candidates"] if c["id"] == target)
    return meeting.model_copy(update={"opportunity_id": target}), evidence, record["order_ref"]


def directory(engine: Engine):
    with engine.connect() as conn:
        choices = select(contacts.c.name, contacts.c.email).order_by(contacts.c.name)
        m, e = meetings.c, match_events.c
        applied = exists().where(
            operations.c.case_id == m.id,
            operations.c.actor == ACTOR,
            operations.c.status == "applied",
        )
        saved = (
            select(
                m.id, m.title, m.date, applied.label("applied"), e.opportunity_id.label("target")
            )
            .select_from(
                meetings.outerjoin(
                    match_events,
                    (e.meeting_id == m.id) & (e.kind == "confirmed") & (e.actor == ACTOR),
                )
            )
            .where(m.id.like("N%"))
            .order_by(m.date.desc(), m.title, m.id)
        )
        pending = select(operations.c.case_id, operations.c.id, operations.c.attempt).where(
            operations.c.actor == ACTOR,
            operations.c.status == "unknown",
            operations.c.case_id.like("N%"),
        )
        return {
            "contacts": [dict(r) for r in conn.execute(choices).mappings()],
            "meetings": [dict(r) for r in conn.execute(saved).mappings()],
            "unresolved": [dict(r) for r in conn.execute(pending).mappings()],
        }


def open_meeting(
    engine: Engine, source: Intake | str, confirm: Confirm | None = None
) -> IntakeResult:
    with engine.begin() as conn:
        if isinstance(source, Intake):
            new = as_meeting(source)
            insert = pg_insert if conn.dialect.name == "postgresql" else sqlite_insert
            conn.execute(
                insert(meetings)
                .values(**new.model_dump(mode="json"))
                .on_conflict_do_nothing(index_elements=["id"])
            )
            source = new.id
        meeting = load(conn, source)
        base = {"id": meeting.id, "title": meeting.title, "date": meeting.date.isoformat()}
        choice = binding(conn, source)
        if choice:
            if confirm and confirm.opportunity_id != choice["opportunity_id"]:
                raise Blocked("This meeting already has a different confirmed target.")
            return IntakeResult(**base, target=choice["opportunity_id"])
        try:
            analysis = analyze_meeting(meeting)
        except ValidationError:
            raise Blocked(
                "Too many mentions to review safely. Use a shorter transcript.", 422
            ) from None
        match = inspect_match(conn, meeting, confirm, analysis=analysis)
        if confirm:
            return IntakeResult(**base, target=match.target_id)
        return IntakeResult(**base, target=None, match=match, analysis=analysis)
