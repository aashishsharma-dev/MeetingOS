"""Join the saved meeting, current match, evidence and read-only field policies."""

import re
from pathlib import Path
from typing import Literal

from sqlalchemy import Connection, Engine, select
from sqlalchemy.exc import NoResultFound

from . import crm, matching
from . import schema_v1 as db
from .domain import Blocked, Change, Contract, Meeting, Metadata, Opportunity, Value
from .extraction.contracts import Analysis, Finding
from .forecast import Forecast, ForecastPolicy, Outcome, decide_date
from .matching import Deal, Match, Revision, Selection, analyze_meeting, inspect_match
from .planning import FIELDS
from .schema_v2 import schema
from .storage import local_engine, seed_if_empty
from .workflow import meeting_for_update

DEFAULT_POLICY = ForecastPolicy()


class MoneyOrBudget(Contract):
    field: Literal["Amount", "Budget_Confirmed__c"]
    original: Value
    status: Outcome
    evidence: list[Finding]
    reason: str
    proposal: Change | None = None


class FollowUp(Contract):
    evidence: Finding
    context: str | None = None
    due: Finding | None
    existing_task: str | None = None
    guidance: str


class Preview(Contract):
    practice: bool
    meeting_id: str
    meeting_date: str
    account: str | None
    match_status: str
    match_reference: str | None
    deal: Deal | None
    policy: ForecastPolicy
    forecast: Forecast
    financials: list[MoneyOrBudget]
    follow_ups: list[FollowUp]


def financial_decision(
    field: str, evidence: list[Finding], record: Opportunity, meta: Metadata | None, contact: str
) -> MoneyOrBudget:
    """Require currency evidence for value changes and explicit authorization for budget."""
    column, expected = FIELDS[field]
    original = getattr(record, column)
    item = evidence[0]

    def result(status: Outcome, reason: str, proposal: Change | None = None):
        return MoneyOrBudget(
            field=field,
            original=original,
            status=status,
            evidence=evidence,
            reason=reason,
            proposal=proposal,
        )

    if not meta or not meta.updateable or meta.type != expected:
        return result("blocked", "Field metadata or edit access is missing.")
    if len({(x.value, x.kind, x.currency) for x in evidence}) != 1:
        return result("clarify", "Conflicting values need reconciliation.")
    if any(x.kind != "confirmed" or x.speaker != contact for x in evidence):
        return result(
            "withhold",
            "A conditional figure, denial or unverified source cannot establish a change.",
        )
    if field == "Amount":
        if not item.currency or item.currency != record.currency:
            return result(
                "clarify",
                f"Confirm the amount in {record.currency}. A currency symbol alone or a different currency is insufficient.",
            )
        if type(item.value) is not int or not 0 < item.value <= 999999999:
            return result(
                "withhold", "This policy accepts positive whole amounts of up to nine digits."
            )
        if not all(
            re.fullmatch(
                r"(?:We|Finance|The CFO) (?:approved|confirmed) (?:the |a )?(?:revised )?contract (?:amount|value) (?:of )?"
                + re.escape(x.span)
                + r"[.]?",
                x.excerpt,
                re.IGNORECASE,
            )
            for x in evidence
        ):
            return result(
                "clarify", "Verify that this is the approved contract total for this opportunity."
            )
        reason = "The customer confirmed a contract amount in the opportunity currency."
    else:
        if item.value is not True or not all(
            re.fullmatch(
                r"(?:We|Finance|The CFO) (?:approved|confirmed) (?:the |our )?budget[.]?",
                x.excerpt,
                re.IGNORECASE,
            )
            for x in evidence
        ):
            return result(
                "clarify",
                "Confirm budget approval separately. Approval of a contract value alone is insufficient.",
            )
        reason = "The customer explicitly confirmed the budget."
    if original == item.value:
        return result("unchanged", "The field already matches the confirmed value.")
    return result(
        "review",
        reason,
        Change(
            source_record=record.id,
            record_version=record.version,
            field=field,
            label=meta.label,
            original=original,
            proposed=item.value,
            line=item.line,
            speaker=item.speaker,
            excerpt=item.excerpt,
            explanation=reason,
            risk="high",
            uncertainty="Check the approval scope and authority of the speaker with the owner.",
        ),
    )


def follow_ups(
    conn: Connection, meeting: Meeting, analysis: Analysis, deal: Deal
) -> list[FollowUp]:
    """Explain requests and promises. No Task creation path exists here."""
    tasks = (
        conn.execute(
            select(db.tasks)
            .where(db.tasks.c.opportunity_id == deal.id, db.tasks.c.status == "Open")
            .order_by(db.tasks.c.id)
        )
        .mappings()
        .all()
    )
    result = []
    for item in analysis.items:
        if item.field != "Action":
            continue
        dates = [x for x in analysis.items if x.field == "DueDate" and x.line == item.line]
        due = dates[0] if len(dates) == 1 else None
        existing = next(
            (t["id"] for t in tasks if t["subject"].lower() in item.excerpt.lower()), None
        )
        context = None
        if existing:
            message = f"Review open task {existing} before creating anything. This request may already be covered."
        elif item.kind == "commitment":
            message = "A recorded promise belongs to the speaker. Check ownership and completion before assigning work."
        elif len(dates) > 1 or (due and due.value is None):
            message = "Ask which day was intended before scheduling. This is a request."
        elif (
            item.line > 1
            and "send that" in item.excerpt.lower()
            and "SOC 2" in meeting.lines[item.line - 2].text
            and meeting.lines[item.line - 2].speaker == item.speaker
        ):
            context = meeting.lines[item.line - 2].text
            message = "Confirm what may be shared, the owner and the deadline. A request for a SOC 2 report does not authorize sending it."
        else:
            message = (
                "Customer request only. Verify the owner and any commitment before creating a task."
            )
        result.append(
            FollowUp(
                evidence=item, context=context, due=due, existing_task=existing, guidance=message
            )
        )
    return result


def preview(engine: Engine, meeting_id: str, policy: ForecastPolicy = DEFAULT_POLICY) -> Preview:
    """All reads share one transaction. Never accept a target or a field value from the UI."""
    with engine.begin() as conn:
        try:
            meeting = meeting_for_update(conn, meeting_id)
        except NoResultFound:
            raise Blocked("Unknown meeting.", 404) from None
        return compare_meeting(conn, meeting, policy)


def field_decisions(
    meeting: Meeting,
    policy: ForecastPolicy,
    analysis: Analysis,
    match: Match,
    deal: Deal | None,
    scope: crm.Scope | None,
) -> tuple[Forecast, list[MoneyOrBudget]]:
    """Apply the same evidence policy without reloading CRM or building unrelated tasks."""
    decision = decide_date(meeting, analysis, match, deal, policy)
    finances = []
    if deal and scope:
        record = next(r for r in scope.records if r.id == deal.id)
        metadata, person = scope.metadata, scope.contact
        for name, field in (("Amount", "Amount"), ("Budget", "Budget_Confirmed__c")):
            evidence = [x for x in analysis.items if x.field == name]
            if evidence:
                finances.append(
                    financial_decision(field, evidence, record, metadata.get(field), person.name)
                )
    return decision, finances


def compare_meeting(conn: Connection, meeting: Meeting, policy: ForecastPolicy) -> Preview:
    """Shared policy evaluation for a caller-owned transaction and trusted source."""
    analysis = analyze_meeting(meeting)
    try:
        scope = crm.read_scope(conn, meeting)
    except Blocked:
        scope = None
    match = inspect_match(conn, meeting, analysis=analysis, scope=scope)
    deal = next((d for d in match.candidates if d.id == match.target_id), None)
    decision, finances = field_decisions(meeting, policy, analysis, match, deal, scope)
    return Preview(
        practice=False,
        meeting_id=meeting.id,
        meeting_date=meeting.date.isoformat(),
        account=match.account,
        match_status=match.status,
        match_reference=match.reply_ref if deal else None,
        deal=deal,
        policy=policy,
        forecast=decision,
        financials=finances,
        follow_ups=follow_ups(conn, meeting, analysis, deal) if deal else [],
    )


def practice(policy: ForecastPolicy = DEFAULT_POLICY) -> Preview:
    """Rehearse a seller-confirmed M03 in private memory, never in the saved workspace."""
    engine = local_engine(Path(":memory:"))
    try:
        with engine.begin() as conn:
            schema.create_all(conn)
            seed_if_empty(conn)
        first = matching.resolve_meeting(engine, "M03")
        reply = matching.resolve_meeting(engine, "M03", Revision(revision=first.revision))
        choices = [d for d in reply.candidates if d.order_ref == reply.reply_ref]
        if not reply.reply_ref or len(choices) != 1:
            raise Blocked("The practice order no longer resolves to one opportunity.")
        matching.resolve_meeting(
            engine,
            "M03",
            Selection(
                revision=reply.revision,
                opportunity_id=choices[0].id,
                reason=f"Simulated seller verified order {reply.reply_ref}.",
            ),
        )
        return preview(engine, "M03", policy).model_copy(update={"practice": True})
    finally:
        engine.dispose()
