"""Controlled local dispatch. Only a current, server-built plan may reach the mock CRM."""

from datetime import date, timedelta
from typing import Literal
from uuid import uuid4

from pydantic import Field
from sqlalchemy import Connection, Engine, select

from . import crm, seller
from .domain import Blocked, Contract, FieldName, Value
from .schema_v1 import tasks
from .schema_v4 import mock_commits, operations
from .workflow import ACTOR, fingerprint, now

Mode = Literal["normal", "timeout_before", "timeout_after", "task_failure"]
Status = Literal["unknown", "retryable", "applied", "blocked"]


class OperationRef(Contract):
    id: str = Field(pattern="^[a-f0-9]{64}$")
    case_id: str | None = Field(default=None, pattern="^N[0-9a-f]{32}$")


class Submit(OperationRef):
    mode: Mode = "normal"
    retry_attempt: int | None = Field(default=None, ge=1)


class Check(OperationRef):
    attempt: int = Field(ge=1)


class FieldUpdate(Contract):
    field: FieldName
    original: Value
    proposed: Value
    revision: int
    token: str


class FollowUp(Contract):
    id: str
    subject: str
    due_date: str


class Plan(Contract):
    id: str
    case_id: str
    opportunity_id: str
    version: int
    changes: list[FieldUpdate]
    task: FollowUp | None


class Receipt(Contract):
    receipt_id: str
    at: str
    after_version: int
    task_id: str | None


class LogEntry(Contract):
    at: str
    attempt: int
    detail: str


class Operation(Contract):
    plan: Plan
    status: Status
    attempt: int
    history: list[LogEntry]
    receipt: Receipt | None = None


class Console(seller.Workspace):
    plans: list[Plan]
    operations: list[Operation]


def plans(conn: Connection, view: seller.Workspace) -> list[Plan]:
    """The browser can select a whole offered plan, never manufacture a patch."""
    approved = [x for x in view.items if x.state == "approved" and not x.stale]
    if not approved:
        return []
    changes = [
        FieldUpdate(
            field=x.change.field,
            original=x.change.original,
            proposed=x.change.proposed,
            revision=x.revision,
            token=x.token,
        ).model_dump()
        for x in approved
    ]
    deal = view.deal

    def offer(task: FollowUp | None = None):
        body = {
            "case_id": view.case_id,
            "opportunity_id": deal.id,
            "version": deal.version,
            "changes": changes,
            "task": task.model_dump() if task else None,
        }
        return Plan(id=fingerprint("execute-v1", ACTOR, body), **body)

    choices = [offer()]
    if view.task_create_allowed and any(c["field"] == "CloseDate" for c in changes):
        task = FollowUp(
            id=f"FOLLOW-{view.case_id}-{deal.id}",
            subject="Verify contract signing timeline",
            due_date=(date.fromisoformat(view.date) + timedelta(days=7)).isoformat(),
        )
        existing = conn.execute(
            select(tasks).where((tasks.c.opportunity_id == deal.id) | (tasks.c.id == task.id))
        ).mappings()
        if not any(
            r["id"] == task.id
            or (
                r["status"] == "Open"
                and " ".join(r["subject"].casefold().split()) == task.subject.casefold()
            )
            for r in existing
        ):
            choices.append(offer(task))
    return choices


def read(row) -> Operation:
    return Operation(**{key: row[key] for key in Operation.model_fields})


def console(
    engine: Engine, decision: seller.Decision | None = None, *, case_id: str | None = None
) -> Console:
    with engine.begin() as conn:
        case = seller.load_case(conn, case_id)
        scope = crm.read_scope(conn, case.meeting)
        rows = conn.execute(
            select(operations).where(
                operations.c.case_id == case.meeting.id,
                operations.c.actor == ACTOR,
                operations.c.opportunity_id == case.meeting.opportunity_id,
            )
        ).mappings()
        history = sorted((read(r) for r in rows), key=lambda op: op.history[-1].at, reverse=True)
        consumed = {c.field for op in history if op.status == "applied" for c in op.plan.changes}
        view = seller.review(conn, case, decision, scope=scope, consumed=consumed)
        offers = [] if any(op.status == "unknown" for op in history) else plans(conn, view)
        return Console(**view.model_dump(), plans=offers, operations=history)


def locked(conn: Connection, key: OperationRef):
    return (
        conn.execute(
            select(operations)
            .where(
                operations.c.id == key.id,
                operations.c.actor == ACTOR,
                operations.c.case_id == (key.case_id or "R01"),
            )
            .with_for_update()
        )
        .mappings()
        .one_or_none()
    )


def note(attempt: int, detail: str):
    return LogEntry(at=now(), attempt=attempt, detail=detail).model_dump()


def transition(
    conn: Connection, row, status: Status, detail: str, receipt: Receipt | None = None
) -> Operation:
    attempt = row["attempt"] + int(status == "unknown")
    values = {
        "status": status,
        "attempt": attempt,
        "history": [*row["history"], note(attempt, detail)],
    }
    if receipt:
        values["receipt"] = receipt.model_dump()
    conn.execute(operations.update().where(operations.c.id == row["id"]).values(**values))
    return read({**row, **values})


def prepare(engine: Engine, request: Submit) -> tuple[Operation, bool]:
    """Commit intent before delivery. A replay reads existing state without dispatching."""
    with engine.begin() as conn:
        case = seller.load_case(conn, request.case_id)
        view = seller.review(conn, case)
        row = locked(conn, request)
        if row and (row["status"] != "retryable" or request.retry_attempt != row["attempt"]):
            return read(row), False
        if not row and request.retry_attempt is not None:
            raise Blocked("There is no failed attempt to retry.")
        if conn.scalar(
            select(operations.c.id).where(
                (
                    (operations.c.case_id == view.case_id)
                    | (operations.c.opportunity_id == view.deal.id)
                ),
                operations.c.status == "unknown",
            )
        ):
            raise Blocked(
                "Check the outstanding operation for this deal in Saved meetings or Seller review first."
            )
        plan = next((p for p in plans(conn, view) if p.id == request.id), None)
        if not plan:
            raise Blocked("Approvals, evidence, access or CRM data changed. Refresh the review.")
        if request.mode == "task_failure" and not plan.task:
            raise Blocked("Select the optional follow-up to rehearse a task failure.", 422)
        if row:
            return transition(
                conn, row, "unknown", "Retry started with the same operation ID."
            ), True
        values = {
            "id": plan.id,
            "case_id": view.case_id,
            "actor": ACTOR,
            "opportunity_id": plan.opportunity_id,
            "plan": plan.model_dump(),
            "attempt": 1,
            "status": "unknown",
            "history": [note(1, "Approved plan recorded before delivery.")],
        }
        conn.execute(operations.insert().values(**values))
        return read({**values, "receipt": None}), True


class TaskFailure(Exception):
    """Exercise a failure after updating fields but before the destination commits."""


def receive(engine: Engine, check: Check, *, fail_task: bool = False):
    """One destination transaction. The operation row fences cancelled or late attempts."""
    with engine.begin() as conn:
        case = seller.load_case(conn, check.case_id)
        scope = crm.read_scope(conn, case.meeting)
        view = seller.review(conn, case, scope=scope)
        row = locked(conn, check)
        if not row or row["status"] != "unknown" or row["attempt"] != check.attempt:
            return
        if conn.scalar(select(mock_commits.c.id).where(mock_commits.c.id == check.id)):
            return
        plan = next((p for p in plans(conn, view) if p.id == check.id), None)
        if not plan or plan.model_dump() != row["plan"]:
            raise Blocked("The approved plan is no longer current.")
        changes = [i.change for i in view.items if i.state == "approved" and not i.stale]
        crm.apply_mock_update(conn, scope.records[0], changes)
        if plan.task:
            if fail_task:
                raise TaskFailure
            conn.execute(
                tasks.insert().values(
                    **plan.task.model_dump(), status="Open", opportunity_id=plan.opportunity_id
                )
            )
        conn.execute(
            mock_commits.insert().values(
                id=plan.id,
                at=now(),
                receipt_id="SIM-" + uuid4().hex[:12],
                after_version=plan.version + 1,
                task_id=plan.task.id if plan.task else None,
            )
        )


def reconcile(engine: Engine, check: Check, *, failure: str | None = None) -> Operation:
    """Serialize against delivery. A negative check also disables that attempt atomically."""
    with engine.begin() as conn:
        row = locked(conn, check)
        if not row:
            raise Blocked("Unknown operation.", 404)
        if row["status"] != "unknown" or row["attempt"] != check.attempt:
            return read(row)
        proof = (
            conn.execute(select(mock_commits).where(mock_commits.c.id == check.id))
            .mappings()
            .one_or_none()
        )
        if proof:
            receipt = Receipt(**{k: proof[k] for k in Receipt.model_fields})
            return transition(
                conn,
                row,
                "applied",
                "Destination receipt verified. No further write needed.",
                receipt,
            )
        if failure == "stale":
            return transition(conn, row, "blocked", "The record or approval changed. Review again.")
        reason = (
            "Task failed. The entire transaction rolled back."
            if failure == "task"
            else "No destination commit. The old attempt was disabled under lock."
        )
        return transition(conn, row, "retryable", reason)


def submit(engine: Engine, request: Submit) -> Operation:
    op, deliver = prepare(engine, request)
    if not deliver:
        return op
    check = Check(id=op.plan.id, attempt=op.attempt, case_id=request.case_id)
    try:
        if request.mode != "timeout_before":
            receive(engine, check, fail_task=request.mode == "task_failure")
    except TaskFailure:
        return reconcile(engine, check, failure="task")
    except Blocked:
        return reconcile(engine, check, failure="stale")
    if request.mode in {"timeout_before", "timeout_after"}:
        # Neither timeout tells the caller whether the remote commit happened.
        with engine.begin() as conn:
            row = locked(conn, check)
            if row["status"] == "unknown" and row["attempt"] == check.attempt:
                log = [
                    *row["history"],
                    note(
                        check.attempt, "Response timed out. Check the destination before retrying."
                    ),
                ]
                conn.execute(
                    operations.update().where(operations.c.id == check.id).values(history=log)
                )
                return read({**row, "history": log})
            return read(row)
    return reconcile(engine, check)
