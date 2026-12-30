from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import func, select

from meetingos import schema_v1 as s
from meetingos import workflow
from meetingos.domain import Approve, Blocked, Reject
from meetingos.storage import initialize
from meetingos.workflow import run


def approve(engine, fields=None):
    review = run(engine, "analyze")
    return run(engine, "approve", review.id, Approve(fields=fields or ["Amount"]))


def count(conn, table):
    return conn.scalar(select(func.count()).select_from(table))


def test_seed_and_evidence(engine):
    with engine.connect() as conn:
        assert [
            count(conn, t)
            for t in (s.accounts, s.contacts, s.opportunities, s.tasks, s.metadata, s.meetings)
        ] == [5, 10, 10, 6, 5, 5]
    initial = run(engine, "analyze")
    assert initial.status == "pending" and initial.receipt is None
    assert initial.account == "Acme Corporation"
    assert [c.original for c in initial.changes] == [250000, "2027-07-31", False]
    for c in initial.changes:
        assert c.source_record == initial.opportunity.id == "O01"
        assert c.record_version == 1 and c.requires_approval
        assert c.excerpt == initial.meeting.lines[c.line - 1].text
        assert c.speaker == "Sarah Johnson" and c.validation == "passed"
        assert c.risk and c.uncertainty and c.explanation


def test_subset_and_restart(engine):
    approved = approve(engine, ["Budget_Confirmed__c", "Amount"])
    assert approved.opportunity.amount == 250000 and not approved.opportunity.budget_confirmed
    assert approved.receipt is None
    assert approved.selected == ["Amount", "Budget_Confirmed__c"]
    result = run(engine, "execute", approved.id)
    assert [e.kind for e in result.events] == ["proposed", "approved", "executed"]
    assert result.opportunity.amount == 350000 and result.opportunity.budget_confirmed
    assert result.opportunity.close_date.isoformat() == "2027-07-31"
    assert result.opportunity.stage == "Qualification"
    with engine.connect() as conn:
        assert (
            conn.scalar(select(s.opportunities.c.amount).where(s.opportunities.c.id == "O02"))
            == 87000
        )
    engine.dispose()
    initialize(engine)
    replay = run(engine, "analyze")
    assert replay == result.model_copy(update={"replayed": True})
    with engine.connect() as conn:
        assert (
            conn.scalar(select(s.opportunities.c.version).where(s.opportunities.c.id == "O01")) == 2
        )
        assert count(conn, s.receipts) == count(conn, s.decisions) == 1


def test_reject_is_final(engine):
    item = run(engine, "analyze")
    rejected = run(engine, "reject", item.id, Reject(reason="  Need signed terms  "))
    assert rejected.status == "rejected" and rejected.selected == []
    with pytest.raises(Blocked):
        run(engine, "execute", item.id)
    with pytest.raises(Blocked):
        run(engine, "approve", item.id, Approve(fields=["Amount"]))
    with engine.connect() as conn:
        assert conn.scalar(select(s.decisions.c.reason)) == "Need signed terms"
        assert count(conn, s.receipts) == 0


@pytest.mark.parametrize(
    "alteration",
    [
        "amount",
        "permission",
        "record",
        "selection",
        "stored_change",
        "snapshot",
        "speaker",
        "stage",
    ],
)
def test_revalidate_before_simulation(engine, alteration):
    approved = approve(engine)
    with engine.begin() as conn:
        opp = s.opportunities.update().where(s.opportunities.c.id == "O01")
        if alteration == "amount":
            conn.execute(
                opp.values(amount=280000)
            )  # Simulate an importer that forgot to bump version.
        elif alteration == "permission":
            conn.execute(
                s.metadata.update().where(s.metadata.c.field == "Amount").values(updateable=False)
            )
        elif alteration == "record":
            conn.execute(opp.values(writable=False))
        elif alteration == "selection":
            conn.execute(s.decisions.update().values(fields=["CloseDate"]))
        elif alteration == "stored_change":
            changes = conn.scalar(select(s.reviews.c.changes))
            changes[0]["proposed"] = 999999
            conn.execute(s.reviews.update().values(changes=changes))
        elif alteration == "snapshot":
            context = conn.scalar(select(s.reviews.c.snapshot))
            context["opportunity"]["amount"] = 1
            conn.execute(s.reviews.update().values(snapshot=context))
        elif alteration == "speaker":
            lines = approved.meeting.model_dump(mode="json")["lines"]
            lines[0]["speaker"] = "Unknown"
            conn.execute(s.meetings.update().where(s.meetings.c.id == "M01").values(lines=lines))
        else:
            conn.execute(opp.values(stage="Closed Lost"))
    with pytest.raises(Blocked):
        run(engine, "execute", approved.id)
    if alteration != "selection":
        with pytest.raises(Blocked):
            run(engine, "analyze")
    with engine.connect() as conn:
        assert count(conn, s.receipts) == 0
        assert (
            conn.scalar(select(s.opportunities.c.version).where(s.opportunities.c.id == "O01")) == 1
        )


def test_history_keeps_original_context(engine):
    approved = approve(engine)
    finished = run(engine, "execute", approved.id)
    with engine.begin() as conn:
        conn.execute(
            s.opportunities.update()
            .where(s.opportunities.c.id == "O01")
            .values(amount=400000, currency="EUR", version=3)
        )
        conn.execute(
            s.meetings.update()
            .where(s.meetings.c.id == "M01")
            .values(lines=[{"speaker": "Unknown", "text": "Revised input"}])
        )
    assert run(engine, "analyze") == finished.model_copy(update={"replayed": True})
    with engine.connect() as conn:
        assert (
            conn.scalar(select(s.opportunities.c.amount).where(s.opportunities.c.id == "O01"))
            == 400000
        )


def test_failed_audit_rolls_back_every_write(engine, monkeypatch):
    approved = approve(engine)

    def fail(*args):
        raise RuntimeError("simulated log failure")

    with monkeypatch.context() as patch:
        patch.setattr(workflow, "audit", fail)
        with pytest.raises(RuntimeError, match="log failure"):
            run(engine, "execute", approved.id)
    with engine.connect() as conn:
        assert count(conn, s.receipts) == 0
        assert (
            conn.scalar(select(s.opportunities.c.amount).where(s.opportunities.c.id == "O01"))
            == 250000
        )
        assert conn.scalar(select(s.reviews.c.status)) == "approved"
    assert run(engine, "execute", approved.id).opportunity.version == 2


def test_concurrent_analysis_and_execution(engine):
    def race(action, key=None):
        barrier = Barrier(3)

        def together(_):
            barrier.wait(timeout=10)
            return run(engine, action, key)

        with ThreadPoolExecutor(max_workers=3) as pool:
            return list(pool.map(together, range(3)))

    initial = race("analyze")
    assert len({item.id for item in initial}) == 1
    assert sum(item.replayed for item in initial) == 2
    result = race("execute", approve(engine).id)
    assert len({item.receipt.id for item in result}) == 1
    assert sum(item.replayed for item in result) == 2
    with engine.connect() as conn:
        assert count(conn, s.receipts) == 1 and count(conn, s.events) == 3
