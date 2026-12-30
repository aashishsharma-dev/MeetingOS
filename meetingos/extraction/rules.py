"""Deterministic baseline. Small English patterns, no model, CRM or label lookup."""

import re

from .contracts import Draft, Kind, Mention, Transcript
from .values import DATES, MONEY

DENIED = re.compile(
    r"\b(?:(?:not|never|hasn['’]t|wasn['’]t|haven['’]t) (?:yet )?(?:approved?|confirmed|authorized|agreed)|declined|rejected|denied|no approval|unapproved|didn't approve|won't sign|cannot sign|not signing|not going to sign)\b",
    re.IGNORECASE,
)
CONDITIONAL = re.compile(
    r"\b(?:if|unless|might|may(?= (?:be|sign|spend|pay|close))|would|could|possibly|pending|subject to|planning figure|contingent)\b",
    re.IGNORECASE,
)
TARGET = re.compile(
    r"\b(?:target(?:ing)?|aim(?:ing)?|expect(?:ed|ing)?|hop(?:e|ing)|forecast|tentative)\b",
    re.IGNORECASE,
)
POSITIVE = re.compile(
    r"\b(?:approv(?:ed|al)|confirm(?:ed|ation)|agreed|authorized|signed off|committed|finalized|set for|will sign)\b",
    re.IGNORECASE,
)
CLOSE = re.compile(
    r"\b(?:sign(?:ature|ing|ed)?|clos(?:e|ing)|execute the (?:agreement|contract))\b", re.IGNORECASE
)
REQUEST = re.compile(
    r"\b(?:(?:can|could|would|will) you|please|(?:would like|want) to (?:review|schedule|receive|see|meet)|we need you to)\b",
    re.IGNORECASE,
)
PROMISE = re.compile(
    r"\b(?:I|we)(?:['’]ll| will| promise to| commit to| can commit to)\s+(?!(?:not|sign|close|need|have|be|consider|try|possibly)\b)\w+",
    re.IGNORECASE,
)
BUDGET = re.compile(r"\b(?:budget|funding)\b", re.IGNORECASE)
EXECUTIVE = re.compile(r"\b(?:CFO|chief financial officer)\b", re.IGNORECASE)


def classify(clause: str) -> Kind:
    if re.search(r"\b(if|unless)\b", clause, re.IGNORECASE):
        return "hypothetical"
    if DENIED.search(clause):
        return "denied"
    if CONDITIONAL.search(clause):
        return "hypothetical"
    if TARGET.search(clause):
        return "target"
    if POSITIVE.search(clause) and "?" not in clause:
        return "confirmed"
    return "ambiguous"


def extract(transcript: Transcript) -> tuple[Draft, None]:
    found = []
    for turn in transcript.turns:
        # Keep sentence boundaries so a later request cannot change an earlier claim.
        for clause in re.split(r"(?<=[.!?;])\s+", turn.text):
            kind = classify(clause)
            action = None
            if REQUEST.search(clause):
                action = "request"
            elif PROMISE.search(clause) and not CONDITIONAL.search(clause) and "?" not in clause:
                action = "commitment"
            if action:
                found.append(Mention(line=turn.line, field="Action", kind=action, span="*"))
            for hit in MONEY.finditer(clause):
                found.append(Mention(line=turn.line, field="Amount", kind=kind, span=hit[0]))
            spend_decision = BUDGET.search(clause) or (
                EXECUTIVE.search(clause) and MONEY.search(clause)
            )
            if spend_decision and kind in ("confirmed", "denied"):
                found.append(Mention(line=turn.line, field="Budget", kind=kind, span="*"))
            for hit in DATES.finditer(clause):
                unclear = hit[0].lower().startswith("next ")
                if CLOSE.search(clause) and not action:
                    found.append(
                        Mention(
                            line=turn.line,
                            field="CloseDate",
                            kind="ambiguous" if unclear else kind,
                            span=hit[0],
                        )
                    )
                elif action:
                    found.append(
                        Mention(
                            line=turn.line,
                            field="DueDate",
                            kind="ambiguous" if unclear else action,
                            span=hit[0],
                        )
                    )
    return Draft(items=list(dict.fromkeys(found))), None
