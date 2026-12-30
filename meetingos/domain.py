"""Data contracts. Only the planner can turn a candidate into a Change."""

from datetime import date
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

FieldName = Literal["Amount", "CloseDate", "Budget_Confirmed__c"]
Value = int | bool | str


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, str_min_length=1)


class Account(Contract):
    id: str
    name: str
    domain: str


class Contact(Contract):
    id: str
    account_id: str
    name: str
    email: str


class Opportunity(Contract):
    id: str
    account_id: str
    contact_id: str
    name: str
    amount: int = Field(ge=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    close_date: date
    budget_confirmed: bool
    stage: str
    owner: str
    version: int = Field(gt=0)
    writable: bool


class Task(Contract):
    id: str
    opportunity_id: str
    subject: str
    due_date: date
    status: Literal["Open", "Completed"]


class Metadata(Contract):
    field: str
    label: str
    type: str
    updateable: bool
    required: bool
    picklist: list[str]


class Dataset(Contract):
    accounts: list[Account]
    contacts: list[Contact]
    opportunities: list[Opportunity]
    tasks: list[Task]
    metadata: list[Metadata]


class Line(Contract):
    speaker: str
    text: str


class Meeting(Contract):
    id: str
    title: str
    date: date
    timezone: str
    contact_email: str
    opportunity_id: str | None
    lines: list[Line] = Field(min_length=1)

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, name: str) -> str:
        try:
            ZoneInfo(name)
        except ZoneInfoNotFoundError as error:
            raise ValueError("Expected an IANA time zone.") from error
        return name


class Candidate(Contract):
    field: str
    value: Value
    currency: str | None = None
    kind: Literal["confirmed", "target", "hypothetical", "request", "ambiguous", "inference"]
    line: int = Field(ge=1)
    speaker: str
    excerpt: str


class Change(Contract):
    source_record: str
    record_version: int
    field: FieldName
    label: str
    original: Value
    proposed: Value
    speaker: str
    line: int
    excerpt: str
    explanation: str
    risk: Literal["medium", "high"]
    uncertainty: str
    validation: Literal["passed"] = "passed"
    requires_approval: Literal[True] = True


class Empty(Contract):
    pass


class Approve(Contract):
    fields: list[FieldName] = Field(min_length=1, max_length=3)

    @field_validator("fields")
    @classmethod
    def unique(cls, fields: list[FieldName]) -> list[FieldName]:
        if len(fields) != len(set(fields)):
            raise ValueError("A field may be selected only once.")
        return fields


class Reject(Contract):
    reason: str = Field(max_length=250)

    @field_validator("reason")
    @classmethod
    def meaningful(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A rejection reason is required.")
        return value.strip()


class Receipt(Contract):
    id: str
    version_before: int
    version_after: int
    applied_at: str


class Event(Contract):
    kind: str
    actor: str
    at: str


class Review(Contract):
    id: str
    replayed: bool
    status: Literal["pending", "approved", "executed", "rejected"]
    meeting: Meeting
    account: str
    opportunity: Opportunity
    changes: list[Change]
    selected: list[FieldName]
    receipt: Receipt | None
    events: list[Event]


class Blocked(Exception):
    """A safe, user-facing refusal by the domain or the state machine."""

    def __init__(self, detail: str, status: int = 409):
        self.detail = detail
        self.status = status
        super().__init__(detail)
