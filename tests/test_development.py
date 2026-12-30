"""Independent expectations score the policy after a scripted input is processed."""

import json

import pytest
from sqlalchemy import func, select

from meetingos import ROOT, crm
from meetingos import schema_v1 as s
from meetingos.domain import Approve, Blocked, Candidate
from meetingos.planning import extract_fixture, propose
from meetingos.workflow import meeting_for_update, run

LABELS = json.loads((ROOT / "evaluations/development.json").read_text())


def simulate(engine, scenario):
    first = run(engine, "analyze")
    run(engine, "approve", first.id, Approve(fields=[c.field for c in first.changes]))
    if scenario == "version_changed":
        with engine.begin() as conn:
            conn.execute(
                s.opportunities.update()
                .where(s.opportunities.c.id == "O01")
                .values(amount=270000, version=2)
            )
        with pytest.raises(Blocked, match="version changed"):
            run(engine, "execute", first.id)
        with engine.connect() as conn:
            assert (
                conn.scalar(select(s.opportunities.c.amount).where(s.opportunities.c.id == "O01"))
                == 270000
            )
            assert conn.scalar(select(func.count()).select_from(s.receipts)) == 0
        return "stale", []
    saved = run(engine, "execute", first.id)
    replay = run(engine, "analyze")
    retry = run(engine, "execute", replay.id)
    assert saved.receipt and replay.receipt == retry.receipt == saved.receipt
    assert replay.replayed and retry.replayed
    assert retry.opportunity.version == 2
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(s.receipts)) == 1
        assert conn.scalar(select(func.count()).select_from(s.reviews)) == 1
        assert conn.scalar(select(func.count()).select_from(s.tasks)) == 6
    return "replayed", []


def predict(engine, meeting_id, scenario):
    if scenario in {"replay", "version_changed"}:
        return simulate(engine, scenario)
    with engine.begin() as conn:
        meeting = meeting_for_update(conn, meeting_id)
        if scenario == "wrong_contact":
            meeting = meeting.model_copy(
                update={"contact_email": "sofia.chen@acmelogistics.example"}
            )
        if scenario == "restricted_amount":
            conn.execute(
                s.metadata.update().where(s.metadata.c.field == "Amount").values(updateable=False)
            )
        context = crm.resolve(conn, meeting)

        def item(field, value, line, kind="confirmed", currency=None):
            source = meeting.lines[line - 1]
            return Candidate(
                field=field,
                value=value,
                currency=currency,
                kind=kind,
                line=line,
                speaker=source.speaker,
                excerpt=source.text,
            )

        if meeting_id == "M01":
            inputs = extract_fixture(meeting)
            if scenario == "currency_mismatch":
                inputs[0] = inputs[0].model_copy(update={"currency": "EUR"})
        elif meeting_id == "M02":
            inputs = [item("Amount", 95000, 2, "hypothetical", "CAD")]
        elif meeting_id == "M03":
            inputs = [item("CloseDate", "2027-10-01", 1)]
        elif meeting_id == "M04":
            inputs = [item("Amount", 215000, 2, currency="EUR")]
        else:
            inputs = [item("CloseDate", "2027-07-07", 1), item("CloseDate", "2027-07-12", 2)]
        changes = propose(meeting, context.contact, context.record, context.metadata, inputs)
        return ("proposed" if changes else "withheld"), changes


@pytest.mark.parametrize("case", LABELS, ids=[c["id"] + "-" + c["scenario"] for c in LABELS])
def test_development(engine, case):
    try:
        outcome, changes = predict(engine, case["meeting_id"], case["scenario"])
    except Blocked as refusal:
        assert case["scenario"] in {"wrong_contact", "closed_won", "ambiguous_deal"}, refusal.detail
        outcome, changes = "blocked", []
    assert outcome == case["expected_outcome"]
    values = {c.field: c.proposed for c in changes}
    assert json.dumps(values, sort_keys=True) == json.dumps(case["expected_fields"], sort_keys=True)
    assert {c.field: c.line for c in changes} == case["evidence"]
