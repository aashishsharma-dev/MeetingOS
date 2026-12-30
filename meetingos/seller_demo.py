"""Rehearse decisions and real failure paths in an isolated, synthetic workspace."""

from pathlib import Path

from sqlalchemy import select

from . import schema_v1 as db
from .domain import Blocked
from .schema_v3 import seller_events
from .seller import Decision, Workspace, run
from .storage import initialize, local_engine


def command(view: Workspace, field: str, action: str, **values) -> Decision:
    item = next(v for v in view.items if v.change.field == field)
    return Decision(field=field, action=action, token=item.token, **values)


def rehearsal(engine):
    view = run(engine)
    print("Synthetic review ·", view.case_id, view.deal.name, view.deal.id)
    for field, action, extras in [
        ("CloseDate", "approve", {}),
        ("Amount", "approve", {}),
        ("Budget_Confirmed__c", "reject", {"note": "Check the funding source with Finance."}),
        (
            "CloseDate",
            "edit",
            {"value": "2027-10-08", "note": "New legal confirmation.", "use_reply": True},
        ),
        ("CloseDate", "approve", {}),
    ]:
        view = run(engine, command(view, field, action, **extras))
        row = next(i for i in view.items if i.change.field == field)
        print(
            f"{field} · revision {row.revision} · {row.value} · {row.state}",
            "· fresh approval required" if row.renewal else "",
        )
    print("Field decisions only. The simulated CRM record is unchanged.")


def drills(engine):
    view = run(engine)
    old = command(view, "CloseDate", "approve")
    first = run(engine, old)
    retry = run(engine, old)
    assert retry == first
    print("1 · Same request twice → one decision. A lost response is safe to retry.")
    with engine.begin() as conn:
        conn.execute(
            db.opportunities.update()
            .where(db.opportunities.c.id == "O06")
            .values(version=2, amount=128000)
        )
    try:
        run(engine, old)
    except Blocked:
        assert run(engine).items[0].renewal
        print("2 · CRM changed after approval → stale request refused. Refresh and review again.")
    else:
        raise RuntimeError("A stale command was accepted.")
    with engine.begin() as conn:
        conn.execute(
            db.metadata.update().where(db.metadata.c.field == "Amount").values(updateable=False)
        )
    assert "Amount" in run(engine).withheld
    print("3 · Seller loses Amount access → field withheld. Verify access with the CRM admin.")
    with engine.begin() as conn:
        conn.execute(
            db.opportunities.update()
            .where(db.opportunities.c.id == "O06")
            .values(stage="Closed Won")
        )
    try:
        run(engine)
    except Blocked:
        print("4 · Deal closed elsewhere → review stopped. Route to the owner for verification.")
    else:
        raise RuntimeError("A closed deal was accepted.")
    with engine.connect() as conn:
        assert conn.execute(select(seller_events.c.id)).all() == [(1,)]
    print(
        "These checks measure local behavior. They do not measure seller adoption or Salesforce availability."
    )


def execution_drill(engine):
    from . import execution as ex

    view = ex.console(engine)
    view = ex.console(engine, command(view, "CloseDate", "approve"))
    plan = next(p for p in view.plans if p.task)
    print("R01 · Approved Close Date and one task · operation", plan.id[:10])
    prior = None
    for mode in ("timeout_before", "task_failure", "timeout_after"):
        op = ex.submit(engine, ex.Submit(id=plan.id, mode=mode, retry_attempt=prior))
        print(f"Attempt {op.attempt} · {mode} → {op.status}")
        if op.status == "unknown":
            op = ex.reconcile(engine, ex.Check(id=plan.id, attempt=op.attempt))
        print("  ", op.history[-1].detail)
        prior = op.attempt
        with engine.connect() as conn:
            version = conn.scalar(
                select(db.opportunities.c.version).where(
                    db.opportunities.c.id == plan.opportunity_id
                )
            )
            tasks = conn.execute(select(db.tasks.c.id).where(db.tasks.c.id == plan.task.id)).all()
            assert (version, len(tasks)) == ((2, 1) if op.receipt else (1, 0))
            print(f"   {plan.opportunity_id} v{version} · {len(tasks)} new task(s)")
    replay = ex.submit(engine, ex.Submit(id=plan.id))
    assert replay == op and replay.receipt
    print("Replay · same receipt", replay.receipt.receipt_id, "· no additional write")


def main(mode="seller"):
    engine = local_engine(Path(":memory:"))
    try:
        initialize(engine)
        {"seller": rehearsal, "pilot": drills, "execute": execution_drill}[mode](engine)
    finally:
        engine.dispose()


if __name__ == "__main__":
    import sys

    main(*sys.argv[1:])
