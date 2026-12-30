"""Run one explicit scripted simulation in a disposable database."""

from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import Engine, func, select

from . import schema_v1 as s
from .domain import Approve
from .storage import initialize, local_engine
from .workflow import run


def demonstrate(engine: Engine) -> None:
    initialize(engine)
    print(f"Meridian Systems · {engine.dialect.name} · fixture extraction · simulated approval")
    review = run(engine, "analyze")
    print(f"{review.account} / {review.opportunity.name} ({review.opportunity.id})")
    for change in review.changes:
        print(
            f"  {change.label}: {change.original} → {change.proposed} · "
            f"{change.risk} risk · {change.validation}"
        )
        print(f"    L{change.line} {change.speaker} — {change.excerpt}")
        print(f"    {change.uncertainty}")
    if review.status != "pending" or len(review.changes) != 3:
        raise RuntimeError("Expected a new Acme review with three changes.")
    decision = Approve(fields=[c.field for c in review.changes])
    approved = run(engine, "approve", review.id, decision)
    if approved.opportunity != review.opportunity or approved.status != "approved":
        raise RuntimeError("Approval must leave the record untouched.")
    print("Simulated reviewer approved all three. No change to CRM yet.")
    result = run(engine, "execute", review.id)
    receipt = result.receipt
    if receipt is None or result.opportunity.stage != "Qualification":
        raise RuntimeError("Missing receipt or unexpected stage.")
    print(
        f"Mock update · version {receipt.version_before} → {receipt.version_after} · "
        f"{receipt.id} · stage retained at {result.opportunity.stage}"
    )
    replay = run(engine, "analyze")
    retry = run(engine, "execute", review.id)
    with engine.connect() as conn:
        count = conn.scalar(select(func.count()).select_from(s.receipts))
    if not (
        replay.replayed
        and retry.replayed
        and receipt == replay.receipt == retry.receipt
        and count == 1
        and retry.opportunity.version == 2
    ):
        raise RuntimeError("Duplicate protection failed.")
    print(f"Replay and execution retry · same receipt {retry.receipt.id} · 1 write")
    print("Audit · " + " → ".join(event.kind for event in retry.events))


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        db = local_engine(Path(directory) / "demo.sqlite3")
        try:
            demonstrate(db)
        finally:
            db.dispose()
