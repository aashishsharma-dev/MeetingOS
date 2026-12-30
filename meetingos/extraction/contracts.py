"""The two providers receive precisely the same numbered, locally dated utterances."""

import json
from datetime import date as Date
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator

from meetingos import DATA
from meetingos.domain import Contract

FieldName = Literal["Amount", "Budget", "CloseDate", "Action", "DueDate"]
Kind = Literal[
    "confirmed", "denied", "target", "hypothetical", "request", "commitment", "ambiguous"
]
Method = Literal["rules", "qwen"]


class Turn(Contract):
    line: int
    speaker: str = Field(max_length=70)
    text: str = Field(max_length=600)


class Transcript(Contract):
    date: str
    timezone: str = Field(max_length=80)
    text: str = Field(max_length=2400)

    @field_validator("date")
    @classmethod
    def iso(cls, value: str) -> str:
        if Date.fromisoformat(value).isoformat() != value:
            raise ValueError("Use YYYY-MM-DD.")
        return value

    @field_validator("timezone")
    @classmethod
    def zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Choose a valid IANA time zone.") from None
        return value

    @field_validator("text")
    @classmethod
    def check_lines(cls, value: str) -> str:
        parse_turns(value)
        return value

    @property
    def turns(self) -> list[Turn]:
        return parse_turns(self.text)


def parse_turns(text: str) -> list[Turn]:
    turns = []
    lines = text.splitlines()
    if len(lines) > 20 or "\x00" in text or not text.strip():
        raise ValueError("Enter 1–20 lines of synthetic dialogue.")
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        speaker, _, quote = line.partition(":")
        if not speaker.strip() or not quote.strip():
            raise ValueError(f"Line {number} needs a speaker followed by a colon and dialogue.")
        turns.append(Turn(line=number, speaker=speaker.strip(), text=quote.strip()))
    return turns


class Example(Contract):
    id: str
    title: str
    transcript: Transcript


def examples() -> list[Example]:
    result = []
    for file in ("meetings.json", "extraction_examples.json"):
        for m in json.loads((DATA / file).read_text()):
            text = "\n".join(f"{s['speaker']}: {s['text']}" for s in m["lines"])
            result.append(
                Example(
                    id=m["id"],
                    title=m["title"],
                    transcript=Transcript(date=m["date"], timezone=m["timezone"], text=text),
                )
            )
    return result


class Mention(Contract):
    line: int
    field: FieldName
    kind: Kind
    span: str


class Draft(Contract):
    items: list[Mention] = Field(max_length=48)


class Finding(Mention):
    speaker: str
    excerpt: str
    start: int
    end: int
    value: str | int | bool | None
    currency: str | None = None
    caution: str | None = None


class Rejected(Contract):
    item: Mention
    reason: str


class Analysis(Contract):
    method: Method
    elapsed_ms: float
    items: list[Finding]
    rejected: list[Rejected]
    warnings: list[str]
    summary: str
    tokens: int | None = None
    error: str | None = None
