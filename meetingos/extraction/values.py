"""Shared literal readers. Neither provider decides which currency a bare dollar sign means."""

import re
from datetime import date, timedelta

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
UNITS = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
MONEY = re.compile(
    rf"(?<![\w.,+\-])(?:(?:USD|CAD|EUR|GBP|[$€£])\s*{UNITS}|{UNITS}\s+(?:euros?|USD|CAD|EUR|GBP))"
    r"(?![\w]|[.,]\d|\s*(?:million|billion|thousand)\b)",
    re.IGNORECASE,
)
DATES = re.compile(
    rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|(?:{'|'.join(MONTHS)}) +\d{{1,2}}(?:,? +\d{{4}})?|"
    rf"(?:(?:next|this) +)?(?:{'|'.join(WEEKDAYS)}))\b",
    re.IGNORECASE,
)


def money(span: str) -> tuple[int, str | None]:
    number = re.search(UNITS, span)[0]
    code = span.replace(number, "").strip().upper()
    currency = {"$": None, "€": "EUR", "£": "GBP", "EURO": "EUR", "EUROS": "EUR"}.get(code, code)
    return int(number.replace(",", "")), currency


def calendar_value(span: str, meeting: date) -> tuple[str | None, str | None]:
    """Interpret English day-level references relative to the supplied local calendar."""
    if span[0].isdigit():
        return date.fromisoformat(span).isoformat(), None
    words = span.title().replace(",", "").split()
    if words[-1] in WEEKDAYS:
        delta = (WEEKDAYS.index(words[-1]) - meeting.weekday()) % 7
        if (
            words[0] == "Next"
            or delta == 0
            or (words[0] == "This" and meeting.weekday() + delta > 6)
        ):
            return None, "Confirm which weekday was intended."
        return (
            meeting + timedelta(days=delta)
        ).isoformat(), "Upcoming weekday inferred from the local meeting date."
    month = MONTHS.index(words[0]) + 1
    explicit = len(words) == 3
    parsed = date(int(words[2]) if explicit else meeting.year, month, int(words[1]))
    if explicit:
        return parsed.isoformat(), None
    if parsed < meeting:
        return None, "The year is missing and this year's date has passed."
    return parsed.isoformat(), "Year inferred from the local meeting date."
