"""Evidence grounding, issue reporting and an extractive, read-only view."""

from datetime import date
from time import perf_counter

from . import qwen, rules
from .contracts import Analysis, Draft, Finding, Mention, Method, Rejected, Transcript, Turn
from .values import DATES, MONEY, calendar_value, money

ALLOWED = {
    "Amount": {"confirmed", "hypothetical", "target", "denied", "ambiguous"},
    "Budget": {"confirmed", "denied"},
    "CloseDate": {"confirmed", "hypothetical", "target", "denied", "ambiguous"},
    "Action": {"request", "commitment"},
    "DueDate": {"request", "commitment", "ambiguous"},
}


def ground(raw: Mention, turn: Turn, meeting: date) -> Finding:
    if raw.kind not in ALLOWED[raw.field]:
        raise ValueError("Invalid claim type for this field.")
    value = None
    caution = None
    currency = None
    if raw.field in {"Budget", "Action"}:
        if raw.span != "*" and raw.span != turn.text:
            raise ValueError("Expected an entire speaker turn.")
        start, end = 0, len(turn.text)
        value = turn.text if raw.field == "Action" else raw.kind == "confirmed"
    else:
        pattern = MONEY if raw.field == "Amount" else DATES
        matches = [m for m in pattern.finditer(turn.text) if m[0] == raw.span]
        if len(matches) != 1:
            raise ValueError("Missing, repeated or incomplete literal in the cited line.")
        start, end = matches[0].span()
        if raw.field == "Amount":
            value, currency = money(raw.span)
            if not currency:
                caution = "Dollar symbol only. Confirm the currency code."
        else:
            try:
                value, caution = calendar_value(raw.span, meeting)
            except (ValueError, OverflowError):
                raise ValueError("Invalid calendar date.") from None
            if raw.kind == "ambiguous":
                value = None
                caution = "Confirm the date before scheduling."
    return Finding(
        line=raw.line,
        field=raw.field,
        kind=raw.kind,
        span=turn.text[start:end],
        speaker=turn.speaker,
        excerpt=turn.text,
        start=start,
        end=end,
        value=value,
        currency=currency,
        caution=caution,
    )


def summarize(items: list[Finding]) -> str:
    """Use attributed wording. No extra generative call and no invented commitments."""
    if not items:
        return "No supported mentions found. Verify the source manually."
    lines = []
    seen = set()
    for item in items:
        if item.line not in seen:
            lines.append(f"{item.speaker} · {item.excerpt}")
            seen.add(item.line)
    return "\n".join(lines[:3])


def validate(
    transcript: Transcript,
    method: Method,
    draft: Draft,
    elapsed_ms: float,
    tokens: int | None = None,
) -> Analysis:
    turns = {t.line: t for t in transcript.turns}
    items = []
    rejected = []
    seen = set()
    for raw in draft.items:
        try:
            if raw.line not in turns:
                raise ValueError("The referenced line does not exist.")
            item = ground(raw, turns[raw.line], date.fromisoformat(transcript.date))
            key = (item.line, item.field, item.kind, item.start, item.end)
            if key in seen:
                raise ValueError("Repeated mention.")
            seen.add(key)
            items.append(item)
        except ValueError as exc:
            rejected.append(Rejected(item=raw, reason=str(exc)))
    items.sort(key=lambda i: (i.line, i.start, i.field))
    warnings = []
    for field in ("Amount", "Budget", "CloseDate"):
        claims = {(x.value, x.currency, x.kind) for x in items if x.field == field}
        if len(claims) > 1:
            warnings.append(
                f"Multiple {field} claims. Reconcile the evidence before choosing a value."
            )
    if any(i.kind == "request" for i in items):
        warnings.append("A customer request still needs an explicit commitment.")
    return Analysis(
        method=method,
        items=items,
        rejected=rejected,
        warnings=warnings,
        summary=summarize(items),
        elapsed_ms=elapsed_ms,
        tokens=tokens,
    )


def analyze(transcript: Transcript, method: Method) -> Analysis:
    start = perf_counter()
    if method == "rules":
        draft, tokens = rules.extract(transcript)
    elif method == "qwen":
        with qwen.session() as predict:
            draft, tokens = predict(transcript)
    else:
        raise ValueError("Unknown provider.")
    return validate(transcript, method, draft, round(1000 * (perf_counter() - start), 3), tokens)
