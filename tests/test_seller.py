"""The decision belongs to a specific field, evidence and opportunity version."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command as migrations
from alembic.config import Config
from sqlalchemy import inspect, select

from meetingos import ROOT, seller
from meetingos import schema_v1 as db
from meetingos.domain import Approve, Blocked
from meetingos.matching import Revision, resolve_meeting
from meetingos.schema_v2 import schema
from meetingos.schema_v3 import seller_events
from meetingos.seller import run
from meetingos.seller_demo import command
from meetingos.storage import initialize
from meetingos.workflow import run as legacy


def base_rows(engine):
    with engine.connect() as conn:
        return {
            t.name: conn.execute(select(t).order_by(*t.primary_key.columns)).all()
            for t in schema.sorted_tables
        }


def item(view, field="CloseDate"):
    return next(i for i in view.items if i.change.field == field)


def change_deal(engine, **values):
    with engine.begin() as conn:
        conn.execute(
            db.opportunities.update().where(db.opportunities.c.id == "O06").values(**values)
        )


def decide(engine, field, action, **values):
    return run(engine, command(run(engine), field, action, **values))


def test_independent_decisions_edits_reapproval_restart(engine):
    before = base_rows(engine)
    start = run(engine)
    assert [x.value for x in start.items] == ["2027-10-01", 138000, True]
    amount_cmd = command(start, "Amount", "approve")
    original = command(start, "CloseDate", "approve")
    run(engine, original)
    run(engine, amount_cmd)
    decide(engine, "Budget_Confirmed__c", "reject", note="Funding not independently verified.")
    revised = decide(
        engine,
        "CloseDate",
        "edit",
        value="2027-10-08",
        use_reply=True,
        note="Correction from legal.",
    )
    assert [i.state for i in revised.items] == ["pending", "approved", "rejected"]
    assert item(revised).renewal and "October 8" in item(revised).change.excerpt
    assert "October 1" in item(revised).history[0].excerpt
    with pytest.raises(Blocked):
        run(engine, original)
    final = decide(engine, "CloseDate", "approve")
    assert item(final).revision == 3 and not item(final).renewal and item(final).state == "approved"
    assert item(final).value == "2027-10-08"
    engine.dispose()
    initialize(engine)
    assert run(engine) == final and base_rows(engine) == before
    with engine.connect() as conn:
        last = (
            conn.execute(select(seller_events).order_by(seller_events.c.id.desc()))
            .mappings()
            .first()
        )
        assert last["snapshot"]["change"]["proposed"] == "2027-10-08"
        assert last["actor"] == "demo-seller" and last["record_version"] == 1


def test_unverified_edit_needs_evidence_and_cannot_override_later_reply(engine):
    decide(engine, "Amount", "approve")
    a = decide(engine, "Amount", "edit", value=140000, note="Unverified note.")
    assert item(a, "Amount").state == "unsupported"
    with pytest.raises(Blocked):
        decide(engine, "Amount", "approve")
    with pytest.raises(Blocked):
        decide(engine, "Amount", "edit", value=142000, note="User claim", use_reply=True)
    b = decide(engine, "Amount", "edit", value=135000, note="Later reply", use_reply=True)
    assert item(b, "Amount").state == "pending" and item(b, "Amount").renewal
    decide(engine, "Amount", "approve")
    c = decide(engine, "Amount", "edit", value=138000, note="Back to the first number")
    assert item(c, "Amount").state == "unsupported" and item(c, "Amount").reply
    assert item(c, "Amount").alternate is None


def test_edit_back_does_not_restore_approval(engine):
    field = "Budget_Confirmed__c"
    decide(engine, field, "approve")
    view = decide(engine, field, "edit", value=False, note="Keep the current value")
    assert item(view, field).state == "unchanged"
    with pytest.raises(Blocked):
        decide(engine, field, "approve")
    back = item(decide(engine, field, "edit", value=True, note="Checked the evidence again"), field)
    assert back.renewal and back.state == "pending"


@pytest.mark.parametrize(
    "field,value",
    [
        ("Amount", True),
        ("Amount", 0),
        ("Amount", -1),
        ("Amount", "138000"),
        ("Budget_Confirmed__c", 1),
        ("CloseDate", "2027-02-30"),
        ("CloseDate", "2027-06-21"),
        ("CloseDate", False),
        ("CloseDate", "2027-10-01"),
    ],
)
def test_bad_edit_cannot_replace_prior_approval(engine, field, value):
    saved = decide(engine, field, "approve")
    with pytest.raises(Blocked):
        decide(engine, field, "edit", value=value, note="Invalid edit")
    assert run(engine) == saved


def test_reject_question_and_draft_are_separate(engine):
    decide(engine, "Amount", "reject", note="Internal note only.")
    decide(engine, "CloseDate", "approve")
    question = decide(engine, "CloseDate", "clarify", note="Is this the final signature?")
    assert "Internal note" not in question.draft and "final signature?" in question.draft
    assert item(question).renewal
    for field in ("Amount", "CloseDate"):
        with pytest.raises(Blocked):
            decide(engine, field, "approve")
        reopened = decide(engine, field, "reopen")
        assert item(reopened, field).state == "pending"
    assert "final signature?" not in reopened.draft


def test_new_record_version_invalidates_approvals_and_clears_draft(engine):
    decide(engine, "Amount", "approve")
    decide(engine, "CloseDate", "clarify", note="Has the deal closed?")
    old = command(run(engine), "Budget_Confirmed__c", "approve")
    change_deal(engine, version=2, amount=128000)
    fresh = run(engine)
    assert item(fresh, "Amount").renewal and item(fresh, "Amount").change.original == 128000
    assert "Has the deal closed?" not in fresh.draft
    assert item(fresh).state == "question" and item(fresh).stale
    with pytest.raises(Blocked):
        run(engine, old)
    result = decide(engine, "Amount", "approve")
    assert item(result, "Amount").history[-1].record_version == 2


@pytest.mark.parametrize(
    "change",
    [
        "policy",
        "speaker",
        "account",
        "evidence",
        "field",
        "version",
        "stage",
        "record",
        "order",
        "replaced",
    ],
)
def test_context_is_rebuilt_under_lock(engine, monkeypatch, change):
    cmd = command(run(engine), "CloseDate", "approve")
    run(engine, cmd)
    case = seller.source()
    if change == "policy":
        case = case.model_copy(update={"policy_id": "Updated policy"})
    if change == "speaker":
        case.meeting.lines[0] = case.meeting.lines[0].model_copy(update={"speaker": "Other"})
    if change == "account":
        case = case.model_copy(update={"account_id": "A04"})
    if change == "evidence":
        first = case.meeting.lines[0]
        case.meeting.lines[0] = first.model_copy(
            update={"text": first.text.replace("October 1", "October 3")}
        )
    if change == "field":
        with engine.begin() as conn:
            conn.execute(
                db.metadata.update()
                .where(db.metadata.c.field == "CloseDate")
                .values(updateable=False)
            )
    if change == "version":
        change_deal(engine, version=2)
    if change == "stage":
        change_deal(engine, stage="Closed Lost")
    if change == "record":
        change_deal(engine, writable=False)
    if change == "order":
        case = case.model_copy(update={"order_ref": "NB-xxxxx"})
    if change == "replaced":
        case = case.model_copy(
            update={
                "meeting": case.meeting.model_copy(update={"opportunity_id": "O05"}),
                "order_ref": "NB-1042",
            }
        )
    monkeypatch.setattr(seller, "source", lambda: case)
    with pytest.raises(Blocked):
        run(engine, cmd)
    if change in {"policy", "version", "evidence"}:
        assert item(run(engine)).renewal and item(run(engine)).stale
    if change in {"field", "speaker"}:
        assert "CloseDate" in run(engine).withheld


def test_missing_input_stops_review(engine, monkeypatch, tmp_path):
    monkeypatch.setattr(seller, "DATA", tmp_path)
    with pytest.raises(Blocked) as caught:
        run(engine)
    assert caught.value.status == 503


def test_retry_concurrency_and_stale_tab(engine):
    view = run(engine)
    cmd = command(view, "CloseDate", "approve")
    barrier = Barrier(3)

    def submit(_):
        barrier.wait(timeout=10)
        return run(engine, cmd)

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(submit, range(3)))
    assert results[0] == results[1] == results[2]
    assert len(item(results[0]).history) == 1
    with pytest.raises(Blocked):
        run(engine, command(view, "CloseDate", "reject", note="Outdated tab"))
    assert item(run(engine)).state == "approved"


def test_migration_preserves_receipt_and_match_history(engine):
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        migrations.downgrade(cfg, "0002_matches")
        assert not inspect(conn).has_table("seller_events")
    initial = legacy(engine, "analyze")
    legacy(engine, "approve", initial.id, Approve(fields=["Amount"]))
    legacy(engine, "execute", initial.id)
    first = resolve_meeting(engine, "M03")
    resolve_meeting(engine, "M03", Revision(revision=first.revision))
    before = base_rows(engine)
    initialize(engine)
    assert inspect(engine).has_table("seller_events")
    assert before == base_rows(engine) and item(run(engine)).revision == 0
