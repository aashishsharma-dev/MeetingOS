"""Explain when a reported signature date supports a proposed forecast change."""

import re
from datetime import date
from typing import Literal

from .domain import Change, Contract, Meeting
from .extraction.contracts import Analysis, Finding
from .matching import Deal, Match

Milestone = Literal["unknown", "signing", "purchase_order"]
Outcome = Literal["blocked", "clarify", "withhold", "unchanged", "review"]


# Conservative English cues. A positive simulation must not erase contrary evidence.
OPEN_ISSUE = re.compile(
    r"\b(?:still (?:need|require|await|waiting)|awaiting|pending|subject to|contingent|"
    r"conditional on|not yet|on hold|prerequisite|outstanding|not final|"
    r"purchase order|countersignature|countersign|postponed|rescheduled|cancelled|canceled|"
    r"cannot sign|won['’]t sign|not sign(?:ing)?|not confirmed|withdrawn|correction)\b",
    re.IGNORECASE,
)


class ForecastPolicy(Contract):
    """What-if assumptions only. No permission to approve or save a forecast."""

    milestone: Milestone = "unknown"
    final: bool = False


class Step(Contract):
    label: str
    detail: str
    result: Literal["pass", "stop", "check", "same"]


class Forecast(Contract):
    status: Outcome
    reason: str
    next_step: str
    evidence: list[Finding]
    checks: list[Step]
    days: int | None = None
    quarter_shift: bool | None = None
    proposal: Change | None = None


def quarter(value: date) -> tuple[int, int]:
    return value.year, (value.month - 1) // 3 + 1


def signature_claim(item: Finding) -> bool:
    # Deliberately narrow. A "confirmed" date for an unrelated meeting, NDA,
    # or a negated signature must never be promoted on the strength of one word.
    return bool(
        re.fullmatch(
            r"(?:(?:our |the )?(?:legal(?: team)?|operations director|customer)|we) confirmed "
            + re.escape(item.span)
            + r" for signing (?:the |our )?(?:[\w-]+ ){0,3}(?:contract|agreement)[.!]?",
            item.excerpt,
            re.IGNORECASE,
        )
        and not re.search(
            r"\b(?:draft|preliminary|nonbinding|tentative|NDA|non-disclosure|confidentiality)\b",
            item.excerpt,
            re.IGNORECASE,
        )
    )


def decide_date(
    meeting: Meeting, analysis: Analysis, match: Match, deal: Deal | None, policy: ForecastPolicy
) -> Forecast:
    """First failing condition wins. No proposal can exist before every check passes."""
    dates = [x for x in analysis.items if x.field == "CloseDate"]
    trace = []
    days = shift = None

    def passed(label: str, detail: str):
        trace.append(Step(label=label, detail=detail, result="pass"))

    def stop(status: Outcome, label: str, reason: str, action: str) -> Forecast:
        result = "same" if status == "unchanged" else "check" if status == "clarify" else "stop"
        trace.append(Step(label=label, detail=reason, result=result))
        return Forecast(
            status=status,
            reason=reason,
            next_step=action,
            evidence=dates,
            checks=trace,
            days=days,
            quarter_shift=shift,
        )

    if deal is None or match.status not in {"confirmed", "linked"} or match.target_id != deal.id:
        return stop(
            "blocked",
            "Opportunity",
            match.explanation,
            "Check the record in Deal matching before comparing forecast values.",
        )
    passed("Opportunity", f"{deal.id} · Open and writable · Version {deal.version}")
    if not match.date_access:
        return stop(
            "blocked",
            "Field access",
            "CloseDate is unavailable, restricted or incorrectly typed.",
            "Verify the field metadata and the seller’s permissions.",
        )
    passed("Field access", "CloseDate is an editable date field.")
    if any(x.item.field == "CloseDate" for x in analysis.rejected):
        return stop(
            "withhold",
            "Date evidence",
            "A date failed validation.",
            "Verify the original wording and calendar date.",
        )
    if not dates:
        return stop(
            "withhold",
            "Date evidence",
            "No supported signature date was found.",
            "Keep the current forecast.",
        )
    if len({(x.value, x.kind) for x in dates}) > 1:
        return stop(
            "clarify",
            "Date evidence",
            "The speakers give conflicting dates or levels of certainty.",
            "Reconcile the dates with the customer before changing the forecast.",
        )
    item = dates[0]
    if any(
        x.speaker != match.contact
        or x.line < 1
        or x.line > len(meeting.lines)
        or (x.speaker, x.excerpt)
        != (meeting.lines[x.line - 1].speaker, meeting.lines[x.line - 1].text)
        for x in dates
    ):
        return stop(
            "clarify",
            "Source",
            "The source does not match the verified contact and meeting.",
            "Confirm the date with the participant linked to this deal.",
        )
    caveats = [x.caution for x in dates if x.caution]
    if item.kind != "confirmed" or not isinstance(item.value, str) or caveats:
        description = (
            "The date is a target." if item.kind == "target" else f"The date is {item.kind}."
        )
        if caveats:
            description += " " + caveats[0]
        return stop(
            "withhold",
            "Date evidence",
            description,
            "Ask for an explicit signing date including the year.",
        )
    if not all(signature_claim(x) for x in dates):
        return stop(
            "clarify",
            "Milestone evidence",
            "The wording does not establish a supported contract signing date.",
            "Check the event, agreement and certainty with the seller.",
        )
    observed = date.fromisoformat(item.value)
    if observed < meeting.date:
        return stop(
            "withhold",
            "Date evidence",
            "The date precedes this meeting.",
            "Check whether the opportunity is already closed or the date is historical.",
        )
    passed(
        "Date evidence", f"{item.speaker} reported a confirmed signing date on line {item.line}."
    )
    current = date.fromisoformat(deal.close_date)
    days = (observed - current).days
    shift = quarter(current) != quarter(observed)
    if not days:
        return stop(
            "unchanged",
            "Comparison",
            "The reported date already matches CloseDate.",
            "Keep the existing value. No field change is needed.",
        )
    passed(
        "Comparison",
        f"{abs(days)} day{'s' if abs(days) != 1 else ''} {'later' if days > 0 else 'earlier'} · "
        + ("Crosses a calendar quarter" if shift else "Same calendar quarter"),
    )
    if policy.milestone == "unknown":
        return stop(
            "clarify",
            "Forecast rule",
            "The meeting establishes a signing date. The forecast milestone is unknown.",
            "Ask Sales Ops which event defines expected close for this deal.",
        )
    if policy.milestone == "purchase_order":
        return stop(
            "withhold",
            "Forecast rule",
            "The team forecasts purchase order receipt. A signing date cannot establish that date.",
            "Ask for the expected purchase order date. Keep the current close date under review.",
        )
    for number, line in enumerate(meeting.lines, 1):
        if OPEN_ISSUE.search(line.text):
            return stop(
                "clarify",
                "Closing conditions",
                f"Check line {number} from {line.speaker} for a dependency or correction.",
                f"Reconcile this evidence before assuming the signature is final. “{line.text}”",
            )
    if not policy.final:
        return stop(
            "clarify",
            "Forecast rule",
            "Signing counts only if it is the final closing step.",
            "Verify that both parties will sign and no purchase order, approval or other condition remains.",
        )
    passed(
        "Forecast rule",
        "This scenario treats final signature as expected close and assumes all other conditions are clear.",
    )
    reason = "Under these assumptions, the scheduled final signature supports revising the expected close."
    caveat = "Signing is scheduled. Verify finality, remaining conditions and the fiscal period with the owner."
    if deal.stage == "Qualification":
        caveat += " Check why the deal is still in Qualification."
    change = Change(
        source_record=deal.id,
        record_version=deal.version,
        field="CloseDate",
        label="Close date",
        original=deal.close_date,
        proposed=item.value,
        line=item.line,
        speaker=item.speaker,
        excerpt=item.excerpt,
        explanation=reason,
        risk="high" if shift else "medium",
        uncertainty=caveat,
    )
    return Forecast(
        status="review",
        reason=reason,
        next_step="Request seller review. Keep the opportunity open and its stage unchanged.",
        evidence=dates,
        checks=trace,
        days=days,
        quarter_shift=shift,
        proposal=change,
    )
