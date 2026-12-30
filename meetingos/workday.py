"""Seller-only surface. Feed and invitation references are supplied by the server."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import Field, TypeAdapter
from sqlalchemy import Engine, select

from . import DATA, ROOT, execution, intake, seller
from .domain import Blocked, Contract
from .matching import Confirm, Revision, analyze_meeting, inspect_match
from .schema_v3 import seller_events
from .schema_v4 import operations
from .schema_v5 import completed_followups as done
from .seller import Decision
from .storage import initialize, local_engine
from .workflow import ACTOR, now

router = APIRouter()
SELLER = "Avery Brooks"


class Ended(Contract):
    source: intake.Intake
    ended: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    minutes: int = Field(gt=0)
    order: str | None = None


class Choice(Revision):
    opportunity_id: str


class Delivery(Contract):
    id: str = Field(pattern=r"^[a-f0-9]{64}$")
    retry_attempt: int | None = Field(default=None, ge=1)


class Outcome(Contract):
    id: str = Field(pattern=r"^[a-f0-9]{64}$")
    attempt: int = Field(ge=1)


class Completion(Contract):
    line: int = Field(ge=1)
    completed: bool


class Workday:
    """A bounded synthetic calendar. Re-delivery resumes the same saved cases."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.feed = {}
        events = TypeAdapter(list[Ended]).validate_json((DATA / "workday.json").read_bytes())
        for event in events:
            saved = intake.open_meeting(engine, event.source)
            analysis = saved.analysis or analyze_meeting(intake.as_meeting(event.source))
            due = {m.line: m.value for m in analysis.items if m.field == "DueDate"}
            followups = {
                m.line: {"line": m.line, "kind": m.kind, "text": m.excerpt, "due": due.get(m.line)}
                for m in analysis.items
                if m.field == "Action"
                and (
                    (m.speaker == SELLER and m.kind == "commitment")
                    or (m.speaker != SELLER and m.kind == "request")
                )
            }
            self.feed[saved.id] = (event, analysis, followups)

    def event(self, key: str) -> Ended:
        if key not in self.feed:
            raise Blocked("This meeting is not in your inbox.", 404)
        return self.feed[key][0]

    def unconfirmed(self, conn, key):
        """Reuse extraction only after verifying the immutable transcript and current access."""
        source = intake.load(conn, key)
        if intake.binding(conn, key):
            return None
        match = inspect_match(conn, source, analysis=self.feed[key][1])
        if match.status == "blocked":
            raise Blocked(match.explanation)
        return match

    def snapshot(self):
        with self.engine.connect() as conn:
            completed = {
                (r.case_id, r.line): r.at
                for r in conn.execute(select(done).where(done.c.actor == ACTOR))
            }
            unresolved = {
                r.case_id: {"id": r.id, "attempt": r.attempt}
                for r in conn.execute(
                    select(operations.c.case_id, operations.c.id, operations.c.attempt).where(
                        operations.c.status == "unknown", operations.c.actor == ACTOR
                    )
                )
            }
            history = {}
            for row in conn.execute(
                select(seller_events)
                .where(seller_events.c.actor == ACTOR)
                .order_by(seller_events.c.id.desc())
            ):
                history.setdefault(row.case_id, []).append(
                    {
                        "at": row.at,
                        "field": row.field,
                        "action": row.action,
                        "note": row.snapshot["note"],
                        "value": row.snapshot["value"],
                    }
                )

        cards = []
        for key, (event, analysis, followups) in self.feed.items():
            fields = sorted(
                {m.field for m in analysis.items if m.field in {"CloseDate", "Amount", "Budget"}}
            )
            card = {
                "id": key,
                "title": event.source.title,
                "date": event.source.date,
                "ended": event.ended,
                "minutes": event.minutes,
                "order": event.order,
                "fields": fields,
                "summary": " ".join(
                    dict.fromkeys(m.excerpt for m in analysis.items if m.field in fields)
                )
                or event.source.turns[0].text,
                "pending_operation": unresolved.get(key),
                "followups": [
                    {**f, "completed": completed.get((key, line))} for line, f in followups.items()
                ],
            }
            try:
                with self.engine.begin() as conn:
                    m = self.unconfirmed(conn, key)
                if m is None:
                    view = execution.console(self.engine, case_id=key)
                    card.update(
                        account=view.account,
                        review=view,
                        lines=view.lines,
                        decisions=history.get(key, []),
                    )
                else:
                    card.update(account=m.account, match=m, lines=m.lines)
                card["contact"] = next(
                    (s.speaker for s in card["lines"] if s.speaker != SELLER), "Customer"
                )
            except Blocked as error:
                # A restricted deal cannot prevent another review or hide recovery.
                card = {
                    "id": key,
                    "title": event.source.title,
                    "date": event.source.date,
                    "ended": event.ended,
                    "minutes": event.minutes,
                    "account": "Review unavailable",
                    "error": error.detail,
                    "followups": [],
                    "pending_operation": unresolved.get(key),
                }
            cards.append(card)
        return {"seller": SELLER, "meetings": cards}

    def confirm(self, key: str, choice: Choice):
        event = self.event(key)
        # Never trust an order copied out of the transcript or supplied by JS.
        intake.open_meeting(self.engine, key, Confirm(**choice.model_dump(), order_ref=event.order))

    def complete(self, key: str, request: Completion):
        self.event(key)
        if request.line not in self.feed[key][2]:
            raise Blocked("This follow-up is unavailable.", 404)
        with self.engine.begin() as conn:
            if self.unconfirmed(conn, key) is None:
                seller.review(conn, seller.load_case(conn, key))
            match = (
                (done.c.actor == ACTOR) & (done.c.case_id == key) & (done.c.line == request.line)
            )
            if not request.completed:
                conn.execute(done.delete().where(match))
            elif not conn.scalar(select(done.c.at).where(match)):
                conn.execute(
                    done.insert().values(case_id=key, line=request.line, actor=ACTOR, at=now())
                )


@contextmanager
def session(lab: Engine, temporary: bool):
    # Injected engines (tests and showcase) never open the persistent seller database.
    with TemporaryDirectory(prefix="meetingos-sales-") as tmp:
        if temporary:
            path = Path(tmp) / "inbox.sqlite3"
        else:
            original = Path(lab.url.database)
            path = original.parent / "sellers" / original.name
        engine = local_engine(path)
        try:
            initialize(engine)
            yield Workday(engine)
        finally:
            engine.dispose()


@router.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "meetingos/web/inbox.html")


@router.get("/learn", include_in_schema=False)
def labs():
    return FileResponse(ROOT / "meetingos/web/learn.html")


@router.get("/api/workday")
def overview(request: Request):
    return request.app.state.workday.snapshot()


@router.post("/api/workday/{key}/confirm")
def confirm(request: Request, key: str, body: Choice):
    day = request.app.state.workday
    day.confirm(key, body)
    return day.snapshot()


@router.post("/api/workday/{key}/decide")
def decide(request: Request, key: str, body: Decision):
    day = request.app.state.workday
    day.event(key)
    execution.console(day.engine, body, case_id=key)
    return day.snapshot()


@router.post("/api/workday/{key}/apply")
def apply(request: Request, key: str, body: Delivery):
    day = request.app.state.workday
    day.event(key)
    execution.submit(day.engine, execution.Submit(case_id=key, **body.model_dump()))
    return day.snapshot()


@router.post("/api/workday/{key}/check")
def check(request: Request, key: str, body: Outcome):
    day = request.app.state.workday
    day.event(key)
    execution.reconcile(day.engine, execution.Check(case_id=key, **body.model_dump()))
    return day.snapshot()


@router.post("/api/workday/{key}/followup")
def followup(request: Request, key: str, body: Completion):
    day = request.app.state.workday
    day.complete(key, body)
    return day.snapshot()
