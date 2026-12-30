"""Verify persisted effects separately from the response the seller received."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command as migrations
from alembic.config import Config
from sqlalchemy import event, func, inspect, select

from meetingos import ROOT, seller
from meetingos import execution as ex
from meetingos import schema_v1 as db
from meetingos.domain import Blocked
from meetingos.schema_v4 import mock_commits, operations
from meetingos.seller_demo import command
from meetingos.storage import initialize


def approve(engine):
    review = ex.console(engine)
    assert not review.plans
    return ex.console(engine, command(review, "CloseDate", "approve"))


def effects(engine):
    with engine.connect() as conn:
        record = conn.execute(select(db.opportunities).where(db.opportunities.c.id == "O06")).one()
        tasks = conn.scalar(
            select(func.count()).select_from(db.tasks).where(db.tasks.c.id == "FOLLOW-R01-O06")
        )
        proofs = conn.scalar(select(func.count()).select_from(mock_commits))
        return (
            record.version,
            record.close_date,
            record.amount,
            record.budget_confirmed,
            tasks,
            proofs,
        )


BEFORE = (1, "2027-09-15", 126000, False, 0, 0)
AFTER = (2, "2027-10-01", 126000, False, 1, 1)


def test_exact_approved_subset_and_renewal(engine):
    view = approve(engine)
    old = view.plans[0]
    view = ex.console(
        engine,
        command(
            view, "CloseDate", "edit", value="2027-10-08", note="Updated legal date", use_reply=True
        ),
    )
    assert not view.plans
    view = ex.console(engine, command(view, "Amount", "reject", note="Check this figure"))
    view = ex.console(
        engine, command(view, "Budget_Confirmed__c", "clarify", note="Is this funded?")
    )
    view = ex.console(engine, command(view, "CloseDate", "approve"))
    new = view.plans[0]
    assert new.id != old.id and new.changes[0].revision == 3
    with pytest.raises(Blocked):
        ex.submit(engine, ex.Submit(id=old.id))
    assert effects(engine) == BEFORE
    result = ex.submit(engine, ex.Submit(id=new.id))
    assert result.receipt and result.receipt.task_id is None
    assert effects(engine) == (2, "2027-10-08", 126000, False, 0, 1)
    assert not ex.console(engine).plans


def test_new_approval_changes_bundle(engine):
    first = approve(engine)
    second = ex.console(engine, command(first, "Amount", "approve"))
    with pytest.raises(Blocked):
        ex.submit(engine, ex.Submit(id=first.plans[0].id))
    ex.submit(engine, ex.Submit(id=second.plans[0].id))
    assert effects(engine) == (2, "2027-10-01", 138000, False, 0, 1)


def test_timeout_after_commit_survives_restart_and_concurrent_checks(engine):
    key = approve(engine).plans[1].id
    op = ex.submit(engine, ex.Submit(id=key, mode="timeout_after"))
    assert op.status == "unknown" and op.receipt is None and effects(engine) == AFTER
    engine.dispose()
    initialize(engine)
    assert ex.submit(engine, ex.Submit(id=key)) == op
    assert not ex.console(engine).plans
    check = ex.Check(id=key, attempt=1)
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks = list(pool.map(lambda _: ex.reconcile(engine, check), range(3)))
    saved = checks[0]
    assert all(r == saved for r in checks) and saved.status == "applied"
    assert saved.receipt.task_id == "FOLLOW-R01-O06"
    assert ex.submit(engine, ex.Submit(id=key, retry_attempt=1)) == saved
    assert ex.console(engine).operations == [saved] and effects(engine) == AFTER


def test_timeout_before_delivery_blocks_competing_plans_and_fences_late_attempt(engine):
    view = approve(engine)
    other, plan = view.plans
    request = ex.Submit(id=plan.id, mode="timeout_before")
    op = ex.submit(engine, request)
    assert op.status == "unknown" and effects(engine) == BEFORE
    assert ex.submit(engine, ex.Submit(id=plan.id, retry_attempt=1)) == op
    with pytest.raises(Blocked):
        ex.submit(engine, ex.Submit(id=other.id))
    with pytest.raises(Blocked):
        seller.run(engine, command(view, "Amount", "approve"))
    check = ex.Check(id=plan.id, attempt=1)
    failed = ex.reconcile(engine, check)
    assert failed.status == "retryable" and ex.submit(engine, request) == failed
    ex.receive(engine, check)
    retry = ex.Submit(id=plan.id, retry_attempt=1)
    started, send = ex.prepare(engine, retry)
    assert send and started.attempt == 2
    ex.receive(engine, check)
    assert ex.reconcile(engine, check) == started
    assert effects(engine) == BEFORE
    new = ex.Check(id=plan.id, attempt=2)
    ex.receive(engine, new)
    ex.receive(engine, new)
    assert ex.reconcile(engine, new).status == "applied" and effects(engine) == AFTER


def test_partial_failure_rolls_back_and_stale_retry_cannot_send(engine):
    key = approve(engine).plans[1].id
    fail = ex.Submit(id=key, mode="task_failure")
    first = ex.submit(engine, fail)
    assert first.status == "retryable" and effects(engine) == BEFORE
    second = ex.submit(engine, fail.model_copy(update={"retry_attempt": 1}))
    assert second.attempt == 2 and second.status == "retryable"
    assert ex.submit(engine, ex.Submit(id=key, retry_attempt=1)) == second
    assert ex.submit(engine, ex.Submit(id=key, retry_attempt=2)).status == "applied"
    assert effects(engine) == AFTER


@pytest.mark.parametrize(
    "change", ["owner", "version", "field", "task", "policy", "existing_task", "evidence"]
)
def test_changes_between_dispatch_and_commit_stop_delivery(engine, monkeypatch, change):
    key = approve(engine).plans[1].id
    deliver = ex.receive

    def race(db_engine, check, **kw):
        with engine.begin() as conn:
            if change in {"version", "owner"}:
                value = (
                    {"version": 2, "amount": 129000}
                    if change == "version"
                    else {"owner": "New owner"}
                )
                conn.execute(
                    db.opportunities.update().where(db.opportunities.c.id == "O06").values(**value)
                )
            elif change == "field":
                conn.execute(
                    db.metadata.update()
                    .where(db.metadata.c.field == "CloseDate")
                    .values(updateable=False)
                )
            elif change == "existing_task":
                conn.execute(
                    db.tasks.insert().values(
                        id="T-new",
                        opportunity_id="O06",
                        status="Open",
                        due_date="2027-07-01",
                        subject=" Verify CONTRACT   signing timeline ",
                    )
                )
            else:
                case = seller.source()
                patch = {
                    "task": {"task_create_allowed": False},
                    "policy": {"policy_id": "new policy"},
                    "evidence": {
                        "meeting": case.meeting.model_copy(update={"title": "Different meeting"})
                    },
                }[change]
                monkeypatch.setattr(seller, "source", lambda: case.model_copy(update=patch))
        return deliver(db_engine, check, **kw)

    monkeypatch.setattr(ex, "receive", race)
    op = ex.submit(engine, ex.Submit(id=key))
    assert op.status == "blocked" and not op.receipt
    expected = (2, "2027-09-15", 129000, False, 0, 0) if change == "version" else BEFORE
    assert effects(engine) == expected
    if change in {"task", "existing_task"}:
        assert len(ex.console(engine).plans) == 1 and ex.console(engine).plans[0].task is None


def test_concurrent_double_clicks_share_one_result(engine):
    request = ex.Submit(id=approve(engine).plans[1].id)
    barrier = Barrier(4)

    def click(_):
        barrier.wait(timeout=10)
        return ex.submit(engine, request)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(click, range(4)))
    final = ex.submit(engine, request)
    assert final.status == "applied" and final.attempt == 1
    assert all(r == final or r.status == "unknown" for r in results)
    assert ex.console(engine).operations == [final] and effects(engine) == AFTER


def test_an_unexpected_interruption_persists_intent(engine, monkeypatch):
    request = ex.Submit(id=approve(engine).plans[0].id)

    def down(*args, **kw):
        raise ConnectionError

    monkeypatch.setattr(ex, "receive", down)
    with pytest.raises(ConnectionError):
        ex.submit(engine, request)
    op = ex.console(engine).operations[0]
    assert op.status == "unknown" and ex.submit(engine, request) == op
    assert ex.reconcile(engine, ex.Check(id=request.id, attempt=1)).status == "retryable"
    assert effects(engine) == BEFORE


def test_upgrade_preserves_week_five_decisions(engine):
    view = approve(engine)
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        migrations.downgrade(cfg, "0003_seller")
        assert not inspect(conn).has_table(operations.name)
    initialize(engine)
    assert ex.console(engine) == view and effects(engine) == BEFORE


def test_seller_reads_reuse_context_within_each_request(engine):
    reads = []

    @event.listens_for(engine, "before_cursor_execute")
    def count(conn, cursor, sql, *args):
        if sql.lstrip().startswith("SELECT"):
            reads.append(sql)

    first = ex.console(engine)
    assert len(reads) <= 6
    reads.clear()
    ex.console(engine, command(first, "CloseDate", "approve"))
    assert len(reads) <= 8
