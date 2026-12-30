"""One review per meeting. The workflow owns every state transition."""

import hashlib
import json
import logging
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import Connection, Engine, select

from . import crm
from . import schema_v1 as s
from .domain import Approve, Blocked, Change, Meeting, Reject, Review
from .planning import extract_fixture, propose

ACTOR = "demo-seller"
DEMO = "M01"
log = logging.getLogger("meetingos")
Action = Literal["analyze", "approve", "reject", "execute"]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def fingerprint(*parts: Any) -> str:
    encoded = json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def meeting_for_update(conn: Connection, meeting_id: str) -> Meeting:
    row = (
        conn.execute(select(s.meetings).where(s.meetings.c.id == meeting_id).with_for_update())
        .mappings()
        .one()
    )
    return Meeting.model_validate_json(json.dumps(dict(row)))


def plan(meeting: Meeting, context: crm.Context) -> tuple[str, list[dict]]:
    changes = propose(
        meeting, context.contact, context.record, context.metadata, extract_fixture(meeting)
    )
    if not changes:
        raise Blocked("No supported changes to review.")
    items = [change.model_dump(mode="json") for change in changes]
    key = fingerprint(
        meeting.model_dump(mode="json"),
        context.account,
        context.contact,
        context.record.model_dump(mode="json"),
        items,
    )
    return key, items


def audit(conn: Connection, key: str, kind: str) -> None:
    conn.execute(s.events.insert().values(review_id=key, actor=ACTOR, kind=kind, at=now()))


def set_status(conn: Connection, key: str, status: str) -> None:
    conn.execute(s.reviews.update().where(s.reviews.c.id == key).values(status=status))
    audit(conn, key, status)


def decide(conn: Connection, key: str, items: list[dict], request: Approve | Reject) -> None:
    offered = [item["field"] for item in items]
    if isinstance(request, Approve):
        if not set(request.fields) <= set(offered):
            raise Blocked("Only displayed fields can be approved.")
        fields = [field for field in offered if field in request.fields]
        outcome, reason = "approved", None
    else:
        fields, outcome, reason = [], "rejected", request.reason
    conn.execute(
        s.decisions.insert().values(
            review_id=key,
            actor=ACTOR,
            at=now(),
            outcome=outcome,
            fields=fields,
            reason=reason,
            fingerprint=fingerprint(key, fields, outcome, ACTOR),
        )
    )
    set_status(conn, key, outcome)


def execute(conn: Connection, key: str, context: crm.Context, items: list[dict]) -> None:
    decision = (
        conn.execute(select(s.decisions).where(s.decisions.c.review_id == key).with_for_update())
        .mappings()
        .one_or_none()
    )
    if not decision or decision["outcome"] != "approved" or decision["actor"] != ACTOR:
        raise Blocked("Approval is required.")
    fields = decision["fields"]
    digest = fingerprint(key, fields, "approved", ACTOR)
    if digest != decision["fingerprint"]:
        raise Blocked("The approved selection has changed.")
    approved = [Change.model_validate(item) for item in items if item["field"] in fields]
    if fields != [c.field for c in approved]:
        raise Blocked("Approval no longer matches this review.")
    crm.apply_mock_update(conn, context.record, approved)
    updated = (
        conn.execute(select(s.opportunities).where(s.opportunities.c.id == context.record.id))
        .mappings()
        .one()
    )
    conn.execute(
        s.receipts.insert().values(
            result=dict(updated),
            id=f"SIM-{uuid4().hex[:12]}",
            review_id=key,
            fingerprint=digest,
            applied_at=now(),
            version_before=context.record.version,
            version_after=context.record.version + 1,
        )
    )
    set_status(conn, key, "executed")


def view(conn: Connection, key: str, replay: bool) -> Review:
    review = conn.execute(select(s.reviews).where(s.reviews.c.id == key)).mappings().one()
    fields = conn.scalar(select(s.decisions.c.fields).where(s.decisions.c.review_id == key))
    r = s.receipts.c
    receipt = (
        conn.execute(
            select(r.id, r.applied_at, r.version_before, r.version_after, r.result).where(
                r.review_id == key
            )
        )
        .mappings()
        .one_or_none()
    )
    e = s.events.c
    events = conn.execute(
        select(e.actor, e.kind, e.at).where(e.review_id == key).order_by(e.id)
    ).mappings()
    # A receipt describes that transaction, even after later meetings change the deal.
    snapshot = review["snapshot"]
    summary = dict(receipt) if receipt else None
    record = summary.pop("result") if summary else snapshot["opportunity"]
    return Review.model_validate_json(
        json.dumps(
            {
                "id": key,
                "replayed": replay,
                "status": review["status"],
                "meeting": snapshot["meeting"],
                "account": snapshot["account"],
                "opportunity": record,
                "changes": review["changes"],
                "selected": fields or [],
                "receipt": summary,
                "events": [dict(event) for event in events],
            }
        )
    )


def transition(
    conn: Connection, action: Action, key: str | None, request: Approve | Reject | None
) -> Review:
    # This slice addresses one fixture. Lock its parent even before a review exists.
    meeting = meeting_for_update(conn, DEMO)
    review = (
        conn.execute(
            select(s.reviews).where(s.reviews.c.meeting_id == meeting.id).with_for_update()
        )
        .mappings()
        .one_or_none()
    )
    if action != "analyze" and (not review or review["id"] != key):
        raise Blocked("Review not found.", 404)
    if review and review["status"] in {"executed", "rejected"}:
        if action == "analyze" or (action == "execute" and review["status"] == "executed"):
            return view(conn, review["id"], True)
        raise Blocked("This review is closed.")
    context = crm.resolve(conn, meeting)
    if not review:
        key, items = plan(meeting, context)
        conn.execute(
            s.reviews.insert().values(
                id=key,
                meeting_id=meeting.id,
                opportunity_id=context.record.id,
                record_version=context.record.version,
                status="pending",
                changes=items,
                snapshot={
                    "meeting": meeting.model_dump(mode="json"),
                    "account": context.account,
                    "opportunity": context.record.model_dump(mode="json"),
                },
            )
        )
        audit(conn, key, "proposed")
        return view(conn, key, False)

    key, status = review["id"], review["status"]
    if review["opportunity_id"] != context.record.id:
        raise Blocked("Meeting target changed. Review cannot be reused.")
    if action == "reject" and status == "pending" and isinstance(request, Reject):
        decide(conn, key, review["changes"], request)
        return view(conn, key, False)
    if action != "analyze" and (action, status) not in {
        ("approve", "pending"),
        ("execute", "approved"),
    }:
        raise Blocked("This review does not allow that action.")

    # Rebuild evidence, permissions, original values and exact proposals under lock.
    if context.record.version != review["record_version"]:
        raise Blocked("The opportunity version changed. No update was made.")
    current_key, items = plan(meeting, context)
    snapshot = review["snapshot"]
    snapshot_key = fingerprint(
        snapshot["meeting"],
        snapshot["account"],
        context.contact,
        snapshot["opportunity"],
        review["changes"],
    )
    if key != current_key or key != snapshot_key:
        raise Blocked("Values, access or evidence changed. No update was made.")
    if action == "analyze":
        return view(conn, key, True)
    if action == "approve" and isinstance(request, Approve):
        decide(conn, key, items, request)
    elif action == "execute":
        execute(conn, key, context, items)
    else:
        raise Blocked("Invalid decision.")
    return view(conn, key, False)


def run(
    engine: Engine, action: Action, key: str | None = None, request: Approve | Reject | None = None
) -> Review:
    try:
        with engine.begin() as conn:
            result = transition(conn, action, key, request)
    except Blocked as error:
        log.info(json.dumps({"action": action, "blocked": error.status}))
        raise
    log.info(json.dumps({"action": action, "status": result.status, "replay": result.replayed}))
    return result
