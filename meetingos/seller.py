"""Per-field review. Decisions are local history and grant no CRM write capability."""

from datetime import date
from typing import Literal

from pydantic import Field, ValidationError, field_validator, model_validator
from sqlalchemy import Connection, Engine, select

from . import DATA, crm, intake
from .domain import Blocked, Change, Contract, FieldName, Line, Meeting, Value
from .forecast import ForecastPolicy
from .matching import Deal, analyze_meeting, inspect_match
from .recommendations import field_decisions
from .schema_v3 import seller_events as events
from .schema_v4 import operations
from .workflow import ACTOR, fingerprint, now

Action = Literal["approve", "edit", "reject", "clarify", "reopen"]
State = Literal["pending", "approved", "rejected", "question", "unsupported", "unchanged"]
FIELDS = ("CloseDate", "Amount", "Budget_Confirmed__c")


class Correction(Contract):
    date: date
    line: Line


class Case(Contract):
    meeting: Meeting
    account_id: str
    contact_id: str
    order_ref: str | None
    policy_id: str
    task_create_allowed: bool = False
    forecast: ForecastPolicy
    corrections: dict[FieldName, Correction]


def source() -> Case:
    try:
        return Case.model_validate_json((DATA / "seller_review.json").read_bytes())
    except (OSError, ValidationError):
        raise Blocked(
            "Review source unavailable. Keep the manual process and retry later.", 503
        ) from None


def load_case(conn: Connection, key: str | None) -> Case:
    if key is None:
        return source()
    meeting, evidence, order = intake.linked(conn, key)
    return Case(
        meeting=meeting,
        account_id=evidence["account_id"],
        contact_id=evidence["contact_id"],
        order_ref=order,
        policy_id="Meridian demo · final signature v1",
        forecast=ForecastPolicy(milestone="signing", final=True),
        corrections={},
        task_create_allowed=True,
    )


class Decision(Contract):
    field: FieldName
    action: Action
    token: str = Field(pattern="^[0-9a-f]{64}$")
    value: Value | None = None
    note: str | None = Field(default=None, max_length=320)
    use_reply: bool = False

    @field_validator("note")
    @classmethod
    def meaningful(cls, note):
        if note is None or len(note.strip()) < 4:
            raise ValueError("Provide a specific reason or question.")
        return note.strip()

    @model_validator(mode="after")
    def shape(self):
        if (self.action in {"edit", "reject", "clarify"}) != (self.note is not None):
            raise ValueError("Explain the correction, rejection or clarification.")
        if (self.action == "edit") != (self.value is not None) or (
            self.use_reply and self.action != "edit"
        ):
            raise ValueError("Only edits can provide a value.")
        return self


class Event(Contract):
    revision: int
    action: Action
    state: State
    at: str
    actor: str
    note: str | None
    value: Value
    record_version: int
    reply: bool
    excerpt: str
    policy_id: str


class Item(Contract):
    change: Change
    value: Value
    state: State
    token: str
    revision: int
    reply: bool
    alternate: Change | None
    alternate_date: str | None
    renewal: bool
    stale: bool
    history: list[Event]


class Workspace(Contract):
    case_id: str
    date: str
    account: str
    deal: Deal
    order_ref: str | None
    policy_id: str
    items: list[Item]
    withheld: list[str]
    draft: str
    title: str
    lines: list[Line]
    reasons: dict[str, str]
    task_create_allowed: bool


def validate_edit(value: Value, field: str, earliest: date):
    if field == "Amount" and (type(value) is not int or not 0 < value <= 999999999):
        raise Blocked("Enter a positive whole amount of up to nine digits.", 422)
    if field == "Budget_Confirmed__c" and type(value) is not bool:
        raise Blocked("Select Yes or No.", 422)
    if field == "CloseDate":
        try:
            if (
                type(value) is not str
                or date.fromisoformat(value).isoformat() != value
                or date.fromisoformat(value) < earliest
            ):
                raise ValueError
        except ValueError:
            raise Blocked("Enter a valid date on or after the evidence date.", 422) from None


def pending_state(value: Value, change: Change) -> State:
    if value == change.original:
        return "unchanged"
    if value != change.proposed:
        return "unsupported"
    return "pending"


def history_row(row) -> Event:
    data = row["snapshot"]
    return Event(
        **{
            key: row[key]
            for key in ("revision", "action", "state", "at", "actor", "record_version")
        },
        note=data["note"],
        value=data["value"],
        reply=data["reply"],
        excerpt=data["change"]["excerpt"],
        policy_id=data["policy_id"],
    )


def build_item(
    case: Case, initial: Change, context: str, rows: list, alternative: Change | None
) -> Item | None:
    """A later, verified replacement stays authoritative even after the seller edits again."""
    latest = rows[-1] if rows else None
    reply = bool(latest and latest["snapshot"]["reply"])
    correction = case.corrections.get(initial.field)
    if reply and not alternative:
        return None
    change = alternative if reply else initial
    stale = bool(latest and latest["context_id"] != context)
    value = latest["snapshot"]["value"] if latest else change.proposed
    # Old rejections and questions keep the field closed until the seller explicitly reopens it.
    keep = latest and (not stale or latest["state"] in {"rejected", "question"})
    state = latest["state"] if keep else pending_state(value, change)
    past = [history_row(row) for row in rows]
    revision = latest["revision"] if latest else 0
    return Item(
        change=change,
        value=value,
        state=state,
        revision=revision,
        token=fingerprint(context, revision, state, value, reply, change.model_dump()),
        stale=stale,
        renewal=state != "approved" and any(e.action == "approve" for e in past),
        reply=reply,
        alternate=alternative if not reply else None,
        alternate_date=correction.date.isoformat() if correction else None,
        history=past,
    )


def record(conn: Connection, case: Case, item: Item, context: str, rows: list, request: Decision):
    if conn.scalar(
        select(operations.c.id).where(
            operations.c.case_id == case.meeting.id, operations.c.status == "unknown"
        )
    ):
        raise Blocked("Check the outstanding operation before changing this review.")
    action = request.action
    command_id = fingerprint(ACTOR, case.meeting.id, request.model_dump())
    if rows and rows[-1]["command_id"] == command_id and not item.stale:
        return
    if item.token != request.token:
        raise Blocked("This field or its evidence changed. Reload before deciding.")
    current = item.state
    if current in {"rejected", "question"} and action != "reopen":
        raise Blocked("Reopen the field before reviewing it again.")
    change = item.change
    reply = item.reply
    value = item.value
    if action == "approve":
        if current != "pending" or value != change.proposed or value == change.original:
            raise Blocked("Only a supported, pending change can be approved.")
        state = "approved"
    elif action == "edit":
        if request.use_reply:
            if (
                not item.alternate
                or request.value != item.alternate.proposed
                or type(request.value) is not type(item.alternate.proposed)
            ):
                raise Blocked("That value does not match the simulated reply.")
            change = item.alternate
            reply = True
        value = request.value
        validate_edit(
            value,
            request.field,
            case.corrections[request.field].date if reply else case.meeting.date,
        )
        if value == item.value and not request.use_reply:
            raise Blocked("The value is unchanged. Cancel to keep this decision.")
        state = pending_state(value, change)
    elif action == "reopen":
        if current not in {"rejected", "question"}:
            raise Blocked("Only rejected fields and open questions can be reopened.")
        state = pending_state(value, change)
    else:
        state = "rejected" if action == "reject" else "question"
    return (
        conn.execute(
            events.insert()
            .values(
                case_id=case.meeting.id,
                opportunity_id=change.source_record,
                field=request.field,
                actor=ACTOR,
                at=now(),
                action=action,
                state=state,
                context_id=context,
                command_id=command_id,
                record_version=change.record_version,
                revision=item.revision + 1,
                snapshot={
                    "change": change.model_dump(),
                    "value": value,
                    "reply": reply,
                    "note": request.note,
                    "policy_id": case.policy_id,
                    "policy": case.forecast.model_dump(),
                    "source_date": item.alternate_date if reply else case.meeting.date.isoformat(),
                    "order_ref": case.order_ref,
                    "reviewed_token": request.token,
                },
            )
            .returning(events)
        )
        .mappings()
        .one()
    )


def review(
    conn: Connection,
    case: Case,
    request: Decision | None = None,
    *,
    scope: crm.Scope | None = None,
    consumed: set[str] | None = None,
) -> Workspace:
    """Use current records and server policy on every GET and POST. Lock the target before its timeline."""
    meeting = case.meeting
    scope = scope or crm.read_scope(conn, meeting)
    analysis = analyze_meeting(meeting)
    match = inspect_match(conn, meeting, analysis=analysis, scope=scope)
    deal = next((d for d in match.candidates if d.id == match.target_id), None)
    if not deal or match.status != "linked" or deal.order_ref != case.order_ref:
        raise Blocked(
            "No verified open opportunity for this order. Check access and the original meeting.",
            403,
        )
    person, account = scope.contact, scope.account
    if (person.id, account.id) != (case.contact_id, case.account_id):
        raise Blocked("The source relationship changed. Verify the contact and account.", 403)
    (record_now,), metadata = scope.records, scope.metadata
    history = (
        conn.execute(
            select(events)
            .where(events.c.case_id == meeting.id)
            .order_by(events.c.id)
            .with_for_update()
        )
        .mappings()
        .all()
    )
    if any(row["opportunity_id"] != deal.id for row in history):
        raise Blocked("The target changed. Start an independent review for the new opportunity.")

    def policies(source_meeting: Meeting, findings):
        forecast, financials = field_decisions(
            source_meeting, case.forecast, findings, match, deal, scope
        )
        return {"CloseDate": forecast, **{f.field: f for f in financials}}

    evaluated = policies(meeting, analysis)
    eligible = {name: r.proposal for name, r in evaluated.items() if r.proposal}
    reasons = {
        name: r.reason
        for name, r in evaluated.items()
        if not r.proposal and (r.evidence or name != "CloseDate")
    }
    if meeting.id.startswith("N"):
        # An already consumed field may not overwrite a later meeting's update.
        if consumed is None:
            prior = conn.scalars(
                select(operations.c.plan).where(
                    operations.c.case_id == meeting.id, operations.c.status == "applied"
                )
            )
            consumed = {saved["field"] for plan in prior for saved in plan["changes"]}
        for field in consumed:
            eligible.pop(field, None)
            reasons.pop(field, None)
        for rejected in analysis.rejected:
            name = {"Budget": "Budget_Confirmed__c"}.get(rejected.item.field, rejected.item.field)
            if name in FIELDS:
                eligible.pop(name, None)
                reasons[name] = rejected.reason
    items = []
    for field, change in eligible.items():
        rows = [r for r in history if r["field"] == field]
        context = fingerprint(
            "seller-v1",
            ACTOR,
            meeting.model_dump(mode="json"),
            case.policy_id,
            case.forecast.model_dump(),
            case.order_ref,
            person.model_dump(),
            account.model_dump(),
            record_now.model_dump(mode="json"),
            metadata[field].model_dump(),
            metadata["StageName"].model_dump(),
            change.model_dump(),
            case.corrections[field].model_dump(mode="json") if field in case.corrections else None,
        )
        correction = case.corrections.get(field)
        alternate = None
        if correction and correction.date > meeting.date:
            later = meeting.model_copy(update={"date": correction.date, "lines": [correction.line]})
            later_policy = policies(later, analyze_meeting(later)).get(field)
            alternate = later_policy.proposal if later_policy else None
        item = build_item(case, change, context, rows, alternate)
        if not item:
            continue
        if request and request.field == field:
            event = record(conn, case, item, context, rows, request)
            if event:
                item = build_item(case, change, context, [*rows, event], alternate)
            request = None
        items.append(item)
    if request:
        raise Blocked(
            "This field no longer has an eligible recommendation. Reload and check access."
        )
    questions = [x.history[-1].note for x in items if x.state == "question" and not x.stale]
    greeting = f"Hi {person.name.split()[0]},\n\nThank you for discussing {deal.name}."
    body = (
        "Could you help clarify the following?\n\n" + "\n".join("• " + q for q in questions)
        if questions
        else "I’ll follow up if we need any further details."
    )
    return Workspace(
        case_id=meeting.id,
        date=meeting.date.isoformat(),
        account=account.name,
        deal=deal,
        order_ref=case.order_ref,
        policy_id=case.policy_id,
        items=items,
        withheld=[field for field in FIELDS if field not in {x.change.field for x in items}],
        task_create_allowed=case.task_create_allowed,
        lines=meeting.lines,
        title=meeting.title,
        reasons=reasons,
        draft=greeting + " " + body + f"\n\nThanks,\n{deal.owner}",
    )


def run(engine: Engine, request: Decision | None = None) -> Workspace:
    with engine.begin() as conn:
        return review(conn, source(), request)
