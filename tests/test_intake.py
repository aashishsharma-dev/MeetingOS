"""Follow saved evidence through the same services as the HTTP commands."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import func, select

from evaluations.workflow import evaluate
from meetingos import execution as ex
from meetingos import intake
from meetingos import schema_v1 as db
from meetingos.domain import Blocked
from meetingos.matching import Selection, resolve_meeting
from meetingos.schema_v2 import match_events
from meetingos.schema_v4 import mock_commits
from meetingos.seller_demo import command
from meetingos.storage import initialize


def sample(quote="Finance approved the contract value of CAD 78,500."):
    return intake.Intake(
        title="Dispatch pilot approval",
        contact_email="sofia.chen@acmelogistics.example",
        date="2027-07-13",
        timezone="America/Toronto",
        text="Sofia Chen: " + quote,
    )


def choose(engine, source, deal="O03", ref=None):
    return intake.open_meeting(
        engine,
        source.id,
        intake.Confirm(revision=source.match.revision, opportunity_id=deal, order_ref=ref),
    )


def approved(engine, body):
    key = choose(engine, intake.open_meeting(engine, body)).id
    view = ex.console(engine, case_id=key)
    return ex.console(engine, command(view, "Amount", "approve"), case_id=key)


def test_two_fields_one_commit_and_duplicate_title(engine):
    body = sample(
        "Finance approved the contract value of CAD 71,800.\nSofia Chen: Finance confirmed our budget."
    )
    review = approved(engine, body)
    key = review.case_id
    review = ex.console(engine, command(review, "Budget_Confirmed__c", "approve"), case_id=key)
    request = ex.Submit(case_id=key, id=review.plans[0].id)
    receipt = ex.submit(engine, request)
    assert receipt.status == "applied" and not receipt.receipt.task_id
    engine.dispose()
    initialize(engine)
    duplicate = intake.open_meeting(engine, body.model_copy(update={"title": "renamed"}))
    assert duplicate.target == "O03" and duplicate.id == key and duplicate.title == body.title
    assert ex.submit(engine, request) == receipt
    assert not ex.console(engine, case_id=key).plans
    assert intake.directory(engine)["meetings"][0]["applied"]
    with engine.connect() as conn:
        row = conn.execute(select(db.opportunities).where(db.opportunities.c.id == "O03")).one()
        assert (row.amount, row.budget_confirmed, row.version) == (71800, True, 2)
        assert conn.scalar(select(func.count()).select_from(mock_commits)) == 1
        assert conn.scalar(select(func.count()).select_from(match_events)) == 1


def test_unconfirmed_or_stale_candidate_does_not_grant_review(engine):
    entry = intake.open_meeting(engine, sample())
    with pytest.raises(Blocked):
        ex.console(engine, case_id=entry.id)
    with pytest.raises(Blocked):
        choose(engine, entry, "O01")
    with pytest.raises(Blocked):
        resolve_meeting(
            engine,
            entry.id,
            Selection(revision=entry.match.revision, opportunity_id="O03", reason="Bypass"),
        )
    with engine.begin() as conn:
        conn.execute(
            db.opportunities.update().where(db.opportunities.c.id == "O03").values(version=2)
        )
    with pytest.raises(Blocked):
        choose(engine, entry)
    assert choose(engine, intake.open_meeting(engine, entry.id)).target == "O03"


def test_case_scoped_decisions_plans_and_checks(engine):
    first = approved(engine, sample())
    second = approved(engine, sample("Finance approved the contract value of CAD 82,000."))
    with pytest.raises(Blocked):
        ex.console(
            engine, command(first, "Amount", "reject", note="Wrong meeting"), case_id=second.case_id
        )
    key = first.plans[0].id
    with pytest.raises(Blocked):
        ex.submit(engine, ex.Submit(id=key, case_id=second.case_id))
    unknown = ex.submit(engine, ex.Submit(id=key, case_id=first.case_id, mode="timeout_before"))
    assert unknown.status == "unknown"
    with pytest.raises(Blocked):
        ex.reconcile(engine, ex.Check(id=key, case_id=second.case_id, attempt=1))
    with pytest.raises(Blocked):
        ex.submit(engine, ex.Submit(id=second.plans[0].id, case_id=second.case_id))
    assert (
        ex.reconcile(engine, ex.Check(id=key, case_id=first.case_id, attempt=1)).status
        == "retryable"
    )


def test_prior_meeting_cannot_restore_an_old_amount(engine):
    old = approved(engine, sample())
    op = ex.submit(engine, ex.Submit(case_id=old.case_id, id=old.plans[0].id))
    new = approved(engine, sample("Finance approved the contract value of CAD 86,000."))
    ex.submit(engine, ex.Submit(case_id=new.case_id, id=new.plans[0].id))
    reopened = ex.console(engine, case_id=old.case_id)
    assert reopened.operations == [op] and not reopened.items and not reopened.plans
    assert reopened.deal.version == 3 and reopened.deal.amount == 86000


def test_unknown_check_available_after_access_loss(engine):
    first = approved(engine, sample())
    op = ex.submit(
        engine, ex.Submit(case_id=first.case_id, id=first.plans[0].id, mode="timeout_after")
    )
    assert op.status == "unknown"
    with engine.begin() as conn:
        conn.execute(
            db.opportunities.update().where(db.opportunities.c.id == "O03").values(writable=False)
        )
    with pytest.raises(Blocked):
        ex.console(engine, case_id=first.case_id)
    (pending,) = intake.directory(engine)["unresolved"]
    assert ex.reconcile(engine, ex.Check(**pending)).status == "applied"
    assert not intake.directory(engine)["unresolved"]


@pytest.mark.parametrize(
    "quote",
    [
        "This is NB-1042.",
        "Let's discuss the Distribution Center Rollout.",
        "Both NB-1042 and NB-1078 matter.",
    ],
)
def test_text_can_veto_but_never_choose(engine, quote):
    story = sample().model_copy(
        update={
            "text": "Theo Okafor: " + quote,
            "contact_email": "theo.okafor@northbankfoods.example",
        }
    )
    entry = intake.open_meeting(engine, story)
    assert not entry.target and len(entry.match.candidates) == 2
    with pytest.raises(Blocked):
        choose(engine, entry, "O06", "NB-1078")
    assert not intake.open_meeting(engine, entry.id).target


def test_ambiguous_retries_choose_once(engine):
    barrier = Barrier(3)
    body = sample().model_copy(
        update={
            "text": "Theo Okafor: Finance approved the budget.",
            "contact_email": "theo.okafor@northbankfoods.example",
        }
    )

    def ingest(_):
        barrier.wait(timeout=10)
        return intake.open_meeting(engine, body)

    with ThreadPoolExecutor(max_workers=3) as pool:
        entries = list(pool.map(ingest, range(3)))
    assert len({v.id for v in entries}) == 1
    entry = entries[0]
    with pytest.raises(Blocked):
        choose(engine, entry, "O05", "NB-1078")
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda v: choose(engine, v, "O06", "NB-1078"), entries))
    assert all(v.target == "O06" for v in results)
    with pytest.raises(Blocked):
        choose(engine, entry, "O05", "NB-1042")
    assert len(intake.directory(engine)["meetings"]) == 1
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(match_events)) == 1


def test_changed_source_cannot_inherit_approval(engine):
    view = approved(engine, sample())
    with engine.begin() as conn:
        conn.execute(
            db.meetings.update()
            .where(db.meetings.c.id == view.case_id)
            .values(lines=[{"speaker": "Sofia Chen", "text": "Different evidence."}])
        )
    with pytest.raises(Blocked):
        ex.submit(engine, ex.Submit(id=view.plans[0].id, case_id=view.case_id))


def test_no_oversized_amount_enters_a_write_plan(engine):
    key = choose(
        engine,
        intake.open_meeting(
            engine, sample("Finance approved the contract amount of CAD 10000000000.")
        ),
    ).id
    view = ex.console(engine, case_id=key)
    assert not view.plans and not view.items and "Amount" in view.reasons


def test_full_development_matrix():
    rows = evaluate()
    assert len(rows) == 20
    assert all(not r["failed"] for r in rows if r["id"] != "W18")
    # W18 is a documented unsupported phrasing. Allow a future exact success too.
    hard = next(r for r in rows if r["id"] == "W18")
    assert not hard["failed"] or (
        hard["outcome"] == "withheld" and hard["proofs"] == hard["tasks"] == 0
    )
