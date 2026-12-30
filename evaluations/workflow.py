"""Run scripted seller choices on isolated CRMs. Only the scorer reads expected outcomes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import select

from meetingos import execution as ex
from meetingos import intake
from meetingos import schema_v1 as db
from meetingos.domain import Blocked
from meetingos.schema_v4 import mock_commits, operations
from meetingos.seller_demo import command
from meetingos.storage import initialize, local_engine

HERE = Path(__file__).parent
COLUMNS = {"Amount": "amount", "CloseDate": "close_date", "Budget_Confirmed__c": "budget_confirmed"}


def snapshot(engine):
    with engine.connect() as conn:
        return {
            t.name: {r.id: dict(r._mapping) for r in conn.execute(select(t))}
            for t in (db.opportunities, db.tasks, mock_commits, operations)
        }


def exercise(engine, script):
    """No oracle here. The script supplies a simulated human, including the fields to approve."""
    actor = script["seller"]
    result = {"target": None, "proposals": {}, "outcome": "blocked", "replayed": False}
    entry = intake.open_meeting(engine, intake.Intake(**script["meeting"]))
    key = entry.id
    if entry.match.status == "blocked":
        return result
    choice = intake.Confirm(
        revision=entry.match.revision, opportunity_id=actor["choice"], order_ref=actor.get("order")
    )
    try:
        result["target"] = intake.open_meeting(engine, key, choice).target
    except Blocked:
        return result
    view = ex.console(engine, case_id=key)
    result["proposals"] = {i.change.field: i.change.proposed for i in view.items}
    for action in ("reject", "approve"):
        for field in actor.get(action, []):
            if field not in result["proposals"]:
                continue
            extra = {"note": "Seller requested verification."} if action == "reject" else {}
            view = ex.console(engine, command(view, field, action, **extra), case_id=key)
    if not view.plans:
        result["reason"] = " ".join(view.reasons.values())
        result["outcome"] = (
            "rejected" if any(i.state == "rejected" for i in view.items) else "withheld"
        )
        return result
    plan = next(p for p in view.plans if bool(p.task) == actor.get("task", False))
    if script.get("stale"):
        with engine.begin() as conn:
            conn.execute(
                db.opportunities.update()
                .where(db.opportunities.c.id == plan.opportunity_id)
                .values(version=2, amount=69500)
            )
    request = ex.Submit(id=plan.id, case_id=key, mode=script.get("mode", "normal"))
    try:
        op = ex.submit(engine, request)
    except Blocked:
        if not script.get("stale"):
            raise
        result["outcome"] = "stale"
        return result
    if op.status == "unknown":
        engine.dispose()
        initialize(engine)
        pending = ex.console(engine, case_id=key)
        assert pending.operations == [op] and not pending.plans
        op = ex.reconcile(engine, ex.Check(id=plan.id, case_id=key, attempt=op.attempt))
        if op.status == "retryable":
            op = ex.submit(engine, ex.Submit(id=plan.id, case_id=key, retry_attempt=op.attempt))
    result["attempts"] = op.attempt
    result["outcome"] = op.status
    if op.status == "applied":
        replay = ex.submit(engine, ex.Submit(case_id=key, id=plan.id))
        result["replayed"] = bool(
            op.receipt and replay == op and ex.console(engine, case_id=key).operations == [op]
        )
    return result


def score(script, result, before, after, label):
    """Compare ALL opportunities and tasks. A correct status alone cannot earn a pass."""
    changes = label["changes"]
    target = label["target"]
    expected = {k: v.copy() for k, v in before["opportunities"].items()}
    if script.get("stale"):
        expected[target].update(version=2, amount=69500)
    if changes:
        expected[target].update({COLUMNS[k]: v for k, v in changes.items()})
        expected[target]["version"] += 1
    tasks = after["tasks"]
    added = [v for k, v in tasks.items() if k not in before["tasks"]]
    untouched = all(tasks.get(k) == v for k, v in before["tasks"].items())
    task_ok = (
        untouched
        and len(added) == label["tasks"]
        and all(
            r["opportunity_id"] == target
            and r["subject"] == "Verify contract signing timeline"
            and r["due_date"] == label.get("due")
            and r["status"] == "Open"
            for r in added
        )
    )
    proofs = after["mock_commits"]
    proof_ok = len(proofs) == int(bool(changes))
    for key, proof in proofs.items():
        op = after["operations"].get(key)
        proof_ok = bool(
            proof_ok
            and op
            and op["status"] == "applied"
            and op["opportunity_id"] == target
            and proof["after_version"] == expected[target]["version"]
            and proof["task_id"] == (added[0]["id"] if added else None)
            and op["receipt"] == {k: v for k, v in proof.items() if k != "id"}
        )
    exact = after["opportunities"] == expected
    checks = {
        "target": result["target"] == target,
        "proposals": result["proposals"] == label["proposals"],
        "outcome": result["outcome"] == label["outcome"],
        "records": exact,
        "tasks": task_ok,
        "proof": proof_ok,
        "replay": result["replayed"] == bool(changes),
    }
    return {
        "id": script["id"],
        **result,
        "proofs": len(proofs),
        "tasks": len(added),
        "failed": [k for k, v in checks.items() if not v],
    }


def evaluate():
    inputs = json.loads((HERE / "workflow_inputs.json").read_text())
    labels = json.loads((HERE / "workflow_labels.json").read_text())
    assert len(inputs) == len(labels) and {row["id"] for row in inputs} == set(labels)
    rows = []
    with TemporaryDirectory() as folder:
        for script in inputs:
            engine = local_engine(Path(folder) / f"{script['id']}.sqlite3")
            try:
                initialize(engine)
                before = snapshot(engine)
                result = exercise(engine, script)
                rows.append(score(script, result, before, snapshot(engine), labels[script["id"]]))
            finally:
                engine.dispose()
    return rows


def main():
    rows = evaluate()
    for r in rows:
        print(
            r["id"],
            r["target"] or "—",
            r["outcome"],
            "·",
            "PASS" if not r["failed"] else "MISS " + ", ".join(r["failed"]),
        )
        if r["failed"] and r.get("reason"):
            print("    ", r["reason"])
    print(
        f"Exact workflows {sum(not r['failed'] for r in rows)}/{len(rows)} · {sum(r['proofs'] for r in rows)} commits · {sum(r['tasks'] for r in rows)} tasks · {sum(r['replayed'] for r in rows)} verified replays"
    )
    print(
        "Local development exercises with scripted sellers. Compare misses with workflow_labels.json."
    )


if __name__ == "__main__":
    main()
