"""Read-only extraction boundary and deterministic opportunity policy."""

import json
import re
from collections import defaultdict
from datetime import date

from pydantic import TypeAdapter

from . import DATA
from .domain import Blocked, Candidate, Change, Meeting, Metadata, Opportunity

# The field names are trusted code. Never pass arbitrary model keys to SQL.
FIELDS = {
    "Amount": ("amount", "currency"),
    "CloseDate": ("close_date", "date"),
    "Budget_Confirmed__c": ("budget_confirmed", "boolean"),
}
RATIONALE = {
    "Amount": (
        "The CFO approved a revised contract value.",
        "USD comes from the deal context. Verify the currency.",
        "high",
    ),
    "CloseDate": (
        "Procurement needs more time before signature.",
        "The forecast could move. The year comes from the meeting date.",
        "medium",
    ),
    "Budget_Confirmed__c": (
        "CFO approval supports marking the budget as confirmed.",
        "Confirm that CFO sign-off satisfies your budget policy.",
        "medium",
    ),
}


def extract_fixture(meeting: Meeting) -> list[Candidate]:
    # An edited or different transcript cannot silently inherit Acme's candidates.
    original = next(m for m in json.loads((DATA / "meetings.json").read_text()) if m["id"] == "M01")
    if meeting.model_dump(mode="json") != original:
        raise Blocked("No extraction fixture exists for this meeting.")
    return TypeAdapter(list[Candidate]).validate_json((DATA / "acme_extraction.json").read_bytes())


def evidence_matches(meeting: Meeting, candidate: Candidate, contact: str) -> bool:
    if candidate.line > len(meeting.lines):
        return False
    source = meeting.lines[candidate.line - 1]
    if (
        source.speaker != candidate.speaker
        or contact != source.speaker
        or source.text != candidate.excerpt
    ):
        return False
    # Narrow fixture support checks. These do not classify arbitrary language.
    if candidate.field == "Amount":
        amounts = re.findall(r"(?:\$|[A-Z]{3} )([0-9][0-9,]*)(?![0-9,]|\.\d)", source.text)
        return [item.replace(",", "") for item in amounts] == [str(candidate.value)]
    if candidate.field == "Budget_Confirmed__c":
        return candidate.value is True and "received approval from our CFO" in source.text
    if candidate.field == "CloseDate":
        target = date.fromisoformat(str(candidate.value))
        month_day = f"{target:%B} {target.day}"
        return f"{month_day}, {target.year}" in source.text or (
            target.year == meeting.date.year
            and re.search(rf"\b{month_day}\b(?!,? \d{{4}})", source.text) is not None
        )
    return False


def valid_value(candidate: Candidate, record: Opportunity, meeting: Meeting) -> bool:
    value = candidate.value
    if candidate.field == "Amount":
        return (
            type(value) is int
            and 0 <= value <= 2_147_483_647
            and candidate.currency == record.currency
        )
    if candidate.field == "Budget_Confirmed__c":
        return type(value) is bool
    if candidate.field == "CloseDate" and isinstance(value, str):
        try:
            target = date.fromisoformat(value)
        except ValueError:
            return False
        return target.isoformat() == value and target >= meeting.date
    return False


def propose(
    meeting: Meeting,
    contact: str,
    record: Opportunity,
    metadata: dict[str, Metadata],
    candidates: list[Candidate],
) -> list[Change]:
    """Suppress the whole field on conflict, poor evidence, bad type or missing permission."""
    if not record.writable:
        raise Blocked("The opportunity is read-only.", 403)
    stages = metadata.get("StageName")
    if not stages or record.stage not in stages.picklist:
        raise Blocked("Opportunity stage is missing or unknown.")
    if record.stage in {"Closed Won", "Closed Lost"}:
        raise Blocked("Closed opportunities require a separate review.")
    if meeting.opportunity_id != record.id:
        raise Blocked("Confirm the opportunity before review.")
    grouped: dict[str, list[Candidate]] = defaultdict(list)
    for c in candidates:
        grouped[c.field].append(c)
    result = []
    old = record.model_dump(mode="json")
    for field, (column, datatype) in FIELDS.items():
        meta = metadata.get(field)
        group = grouped[field]
        if not group or not meta or not meta.updateable or meta.type != datatype:
            continue
        candidate = group[0]
        if any(other != candidate for other in group[1:]):
            continue
        if candidate.kind != "confirmed" and not (
            field == "CloseDate" and candidate.kind == "target"
        ):
            continue
        if not valid_value(candidate, record, meeting) or old[column] == candidate.value:
            continue
        if not evidence_matches(meeting, candidate, contact):
            continue
        why, caveat, risk = RATIONALE[field]
        result.append(
            Change(
                source_record=record.id,
                record_version=record.version,
                field=field,
                label=meta.label,
                original=old[column],
                proposed=candidate.value,
                line=candidate.line,
                speaker=candidate.speaker,
                excerpt=candidate.excerpt,
                explanation=why,
                risk=risk,
                uncertainty=caveat,
            )
        )
    return result
