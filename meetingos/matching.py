"""Resolve a meeting's target without approving a field change or modifying CRM."""

import json
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import Field, field_validator
from sqlalchemy import Connection, Engine, select
from sqlalchemy.exc import NoResultFound

from . import DATA, crm
from .domain import Blocked, Contract, Line, Meeting, Opportunity
from .extraction.contracts import Analysis, Transcript
from .extraction.pipeline import analyze
from .schema_v2 import match_events
from .workflow import ACTOR, fingerprint, meeting_for_update, now


class Revision(Contract):
    revision: str = Field(pattern="^[0-9a-f]{64}$")


class Confirm(Revision):
    opportunity_id: str = Field(max_length=40)
    order_ref: str | None = Field(default=None, max_length=64)


class Selection(Revision):
    opportunity_id: str = Field(max_length=40)
    reason: str = Field(max_length=240)

    @field_validator("reason")
    @classmethod
    def specific(cls, reason: str) -> str:
        if len(reason.strip()) < 4:
            raise ValueError("Describe the evidence for this choice.")
        return reason.strip()


class Deal(Contract):
    id: str
    name: str
    order_ref: str | None
    owner: str
    stage: str
    amount: int
    currency: str
    close_date: str
    version: int


class History(Contract):
    kind: str
    actor: str
    at: str
    opportunity_id: str | None
    record_version: int | None
    reason: str


class Match(Contract):
    meeting_id: str
    title: str
    date: str
    email: str
    lines: list[Line]
    contact: str | None = None
    contact_id: str | None = None
    account: str | None = None
    account_id: str | None = None
    status: Literal["linked", "ambiguous", "needs_confirmation", "confirmed", "blocked"]
    explanation: str
    candidates: list[Deal] = Field(default_factory=list)
    target_id: str | None = None
    revision: str | None = None
    can_clarify: bool = False
    reply: str | None = None
    reply_ref: str | None = None
    date_access: bool = False
    date_mentions: list[str] = Field(default_factory=list)
    events: list[History] = Field(default_factory=list)
    prior_context: bool = False


def display_record(opp: Opportunity, refs: dict[str, str]) -> Deal:
    return Deal(
        id=opp.id,
        name=opp.name,
        owner=opp.owner,
        order_ref=refs.get(opp.id),
        amount=opp.amount,
        currency=opp.currency,
        stage=opp.stage,
        close_date=opp.close_date.isoformat(),
        version=opp.version,
    )


def mock_references() -> dict:
    # Separate fixture. A speaker mentioning an ID in a transcript cannot supply this evidence.
    return json.loads((DATA / "matching.json").read_text())


def analyze_meeting(meeting: Meeting) -> Analysis:
    """Show what was said. These values have no role in ranking or selecting deals."""
    transcript = Transcript(
        date=meeting.date.isoformat(),
        timezone=meeting.timezone,
        text="\n".join(f"{s.speaker}: {s.text}" for s in meeting.lines),
    )
    return analyze(transcript, "rules")


def close_date_mentions(analysis: Analysis) -> list[str]:
    return [
        f"L{x.line} · {x.kind} · {x.value or x.span}"
        for x in analysis.items
        if x.field == "CloseDate"
    ]


@dataclass(frozen=True)
class ResolutionReview:
    meeting_id: str
    context_id: str
    revision: str
    account_id: str
    contact_id: str
    deals: list[Deal]
    reply_ref: str | None
    clarified: bool
    confirmed_id: str | None
    reason: str | None


def verified_choice(review: ResolutionReview, command: Selection) -> Deal:
    """Recompute the admissible choice. Never accept an order reference from the browser."""
    if review.reply_ref and not review.clarified:
        raise Blocked("Clarify the order number before choosing a rollout.")
    chosen = next((d for d in review.deals if d.id == command.opportunity_id), None)
    if not chosen:
        raise Blocked("Choose a currently eligible opportunity.", 403)
    if review.reply_ref:
        matches = [d.id for d in review.deals if d.order_ref == review.reply_ref]
        if matches != [chosen.id]:
            raise Blocked(
                "That choice does not uniquely match the follow-up order number. Check both references."
            )
    return chosen


def imported_choice(meeting: Meeting, review: ResolutionReview, confirm: Confirm) -> Selection:
    if confirm.revision != review.revision:
        raise Blocked("Candidates or access changed. Reload and verify the deal again.")
    target = next((d for d in review.deals if d.id == confirm.opportunity_id), None)
    if not target:
        raise Blocked("Choose an eligible deal for this contact.")
    reason = "Seller verified the opportunity against the meeting."
    if len(review.deals) > 1 or target.order_ref or confirm.order_ref:
        ref = (confirm.order_ref or "").strip().upper()
        if not ref or [d.id for d in review.deals if d.order_ref == ref] != [target.id]:
            raise Blocked("Verify the order independently. It must uniquely match the chosen deal.")
        reason = f"Seller verified order {ref}."
    # Text can contradict a choice but never authorizes one.
    text = " ".join(line.text for line in meeting.lines).casefold()
    refs = set(re.findall(r"\bnb-\d+\b", text))
    if (refs and refs != {(target.order_ref or "").casefold()}) or any(
        d.id != target.id and d.name.casefold() in text for d in review.deals
    ):
        raise Blocked("The meeting mentions another deal. Clarify the target before continuing.")
    return Selection(revision=confirm.revision, opportunity_id=target.id, reason=reason)


def record_decision(conn: Connection, review: ResolutionReview, command: Revision) -> None:
    """Replayed identical commands are safe. A second, different confirmation is refused."""
    retry = (
        type(command) is Revision
        and review.clarified
        and command.revision == fingerprint(review.context_id, False)
    )
    if command.revision != review.revision and not retry:
        raise Blocked(
            "Meeting, evidence or access changed. Reload and review the current candidates."
        )
    selected = None
    if isinstance(command, Selection):
        selected = verified_choice(review, command)
        if review.confirmed_id:
            if (review.confirmed_id, review.reason) != (selected.id, command.reason):
                raise Blocked("An earlier confirmation already settled this review.")
            return
        reason = command.reason
    else:
        if not review.reply_ref:
            raise Blocked("There is no simulated follow-up for this meeting.")
        if review.clarified:
            return
        reason = "Opened the synthetic order confirmation."
    evidence = {
        "contact_id": review.contact_id,
        "account_id": review.account_id,
        "candidates": [
            {"id": d.id, "version": d.version, "order_ref": d.order_ref} for d in review.deals
        ],
        "reply_ref": review.reply_ref,
    }
    conn.execute(
        match_events.insert().values(
            meeting_id=review.meeting_id,
            context_id=review.context_id,
            actor=ACTOR,
            at=now(),
            kind="confirmed" if selected else "clarified",
            opportunity_id=selected.id if selected else None,
            record_version=selected.version if selected else None,
            reason=reason,
            evidence=evidence,
        )
    )


def inspect_match(
    conn: Connection,
    meeting: Meeting,
    command: Revision | None = None,
    *,
    analysis: Analysis | None = None,
    scope: crm.Scope | None = None,
) -> Match:
    """Lock and rebuild scope on every request. Never trust a browser-supplied candidate list."""
    base = {
        "meeting_id": meeting.id,
        "title": meeting.title,
        "date": meeting.date.isoformat(),
        "email": meeting.contact_email,
        "lines": meeting.lines,
    }

    def blocked(message: str) -> Match:
        if command is not None:
            raise Blocked(message)
        return Match(**base, status="blocked", explanation=message)

    try:
        scope = scope or crm.read_scope(conn, meeting)
        contact, account = scope.contact, scope.account
    except Blocked as exc:
        return blocked(exc.detail)
    base.update(
        contact=contact.name, contact_id=contact.id, account=account.name, account_id=account.id
    )
    rows = scope.records
    linked = meeting.opportunity_id is not None
    metadata = scope.metadata
    stage = metadata.get("StageName")
    if not stage or stage.type != "picklist":
        return blocked("Stage metadata is unavailable. Verify access before matching.")
    if linked and not rows:
        return blocked("The meeting link and contact disagree. Verify the original invitation.")
    eligible = [
        r
        for r in rows
        if r.writable and r.stage in stage.picklist and r.stage not in {"Closed Won", "Closed Lost"}
    ]
    if not eligible:
        if linked and rows[0].writable and rows[0].stage in {"Closed Won", "Closed Lost"}:
            return blocked("The linked opportunity is closed. Review an amendment separately.")
        return blocked(
            "No eligible open opportunity. Check the contact relationship and record access."
        )

    references = mock_references()
    deals = [display_record(o, references["order_refs"]) for o in eligible]
    followup = references["simulated_replies"].get(meeting.id) if not linked else None
    if followup is not None:
        if followup.get("account_id") != account.id or followup.get("contact_id") != contact.id:
            return blocked("The follow-up belongs to a different customer. Verify the participant.")
        for key in ("order_ref", "speaker"):
            value = followup.get(key)
            if not isinstance(value, str) or not value.strip():
                return blocked("Incomplete follow-up. Verify the speaker and order number.")
    close_meta = metadata.get("CloseDate")
    base.update(
        candidates=deals,
        date_access=bool(close_meta and close_meta.type == "date" and close_meta.updateable),
        date_mentions=close_date_mentions(analysis or analyze_meeting(meeting)),
    )
    if linked:
        if command:
            raise Blocked("A verified explicit link cannot be overridden here.")
        return Match(
            **base,
            status="linked",
            target_id=deals[0].id,
            explanation="The meeting link, account and primary contact agree. The linked deal is open and writable.",
        )

    context_id = fingerprint(
        "match-v1",
        ACTOR,
        meeting.model_dump(mode="json"),
        contact.model_dump(),
        account.model_dump(),
        [d.model_dump() for d in deals],
        followup,
        stage.model_dump(),
        close_meta.model_dump() if close_meta else None,
    )
    history = (
        conn.execute(
            select(match_events)
            .where(match_events.c.meeting_id == meeting.id)
            .order_by(match_events.c.id)
            .with_for_update()
        )
        .mappings()
        .all()
    )
    current = [r for r in history if r["context_id"] == context_id]
    base["prior_context"] = len(history) > len(current)
    decision = next((r for r in current if r["kind"] == "confirmed"), None)
    clarified = any(r["kind"] == "clarified" for r in current)
    revision = fingerprint(context_id, clarified)
    if command:
        review = ResolutionReview(
            meeting.id,
            context_id,
            revision,
            account.id,
            contact.id,
            deals,
            followup["order_ref"] if followup else None,
            clarified,
            decision["opportunity_id"] if decision else None,
            decision["reason"] if decision else None,
        )
        if isinstance(command, Confirm):
            choice = imported_choice(meeting, review, command)
            record_decision(conn, review, choice)
            return Match(
                **base,
                status="confirmed",
                target_id=choice.opportunity_id,
                explanation="Seller verified this opportunity.",
            )
        record_decision(conn, review, command)
        return inspect_match(conn, meeting, analysis=analysis, scope=scope)

    base.update(
        revision=revision,
        can_clarify=bool(followup and not clarified),
        events=[History(**{key: r[key] for key in History.model_fields}) for r in current],
    )
    if clarified and followup:
        base["reply_ref"] = followup["order_ref"]
        base["reply"] = (
            f"{followup['speaker']} · “Legal confirmed the contract is for order {followup['order_ref']}.”"
        )
    if decision:
        return Match(
            **base,
            status="confirmed",
            target_id=decision["opportunity_id"],
            explanation="The seller confirmed a meeting match. No CRM field change has been approved or applied.",
        )
    if followup and not clarified:
        return Match(
            **base,
            status="ambiguous",
            explanation="The meeting does not identify the rollout. Ask which order legal confirmed before choosing a deal.",
        )
    if followup and sum(d.order_ref == followup["order_ref"] for d in deals) != 1:
        return Match(
            **base,
            status="blocked",
            explanation="The order number does not identify a unique eligible deal. Request clarification.",
        )
    explanation = (
        "Compare the simulated reply with each order reference, then confirm the matching deal."
        if followup
        else "Verify the opportunity with the seller. A contact relationship alone is insufficient."
    )
    return Match(**base, status="needs_confirmation", explanation=explanation)


def resolve_meeting(engine: Engine, meeting_id: str, command: Revision | None = None) -> Match:
    if meeting_id.startswith("N"):
        raise Blocked("Open this transcript from Saved meetings.", 404)
    with engine.begin() as conn:
        try:
            meeting = meeting_for_update(conn, meeting_id)
        except NoResultFound:
            raise Blocked("Unknown meeting.", 404) from None
        return inspect_match(conn, meeting, command)
