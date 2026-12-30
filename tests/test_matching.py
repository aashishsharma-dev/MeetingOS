"""Week 3. Prove that identity and write authorization remain separate."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select

from meetingos import ROOT, matching
from meetingos import schema_v1 as s
from meetingos.domain import Approve, Blocked
from meetingos.matching import Revision, Selection, resolve_meeting
from meetingos.schema_v2 import match_events
from meetingos.storage import initialize
from meetingos.workflow import run


def clarify(engine):
    initial = resolve_meeting(engine, "M03")
    return resolve_meeting(engine, "M03", Revision(revision=initial.revision))


def select_deal(view, record="O06"):
    return Selection(
        revision=view.revision,
        opportunity_id=record,
        reason="Order number verified in the simulated reply.",
    )


def update(engine, table, key, **changes):
    with engine.begin() as conn:
        conn.execute(table.update().where(table.c.id == key).values(**changes))


def test_two_plausible_opportunities_no_default(engine):
    result = resolve_meeting(engine, "M03")
    assert (result.contact_id, result.account_id) == ("C05", "A03")
    assert result.status == "ambiguous" and result.target_id is None and result.reply is None
    assert [(r.id, r.close_date) for r in result.candidates] == [
        ("O05", "2027-09-15"),
        ("O06", "2027-09-15"),
    ]
    assert result.date_mentions == ["L1 · confirmed · 2027-10-01"]
    with pytest.raises(Blocked, match="Clarify"):
        resolve_meeting(engine, "M03", select_deal(result))
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(match_events)) == 0


def test_answer_requires_seller_decision_and_never_changes_crm(engine):
    view = clarify(engine)
    assert view.target_id is None and view.reply_ref == "NB-1078"
    assert view.status == "needs_confirmation"
    with pytest.raises(Blocked, match="order number"):
        resolve_meeting(engine, "M03", select_deal(view, "O05"))
    with pytest.raises(Blocked) as exc:
        resolve_meeting(engine, "M03", select_deal(view, "O01"))
    assert exc.value.status == 403
    result = resolve_meeting(engine, "M03", select_deal(view))
    assert result.target_id == "O06" and result.status == "confirmed"
    assert [e.kind for e in result.events] == ["clarified", "confirmed"]
    engine.dispose()
    initialize(engine)
    assert result == resolve_meeting(engine, "M03")
    assert result == resolve_meeting(engine, "M03", select_deal(view))
    with pytest.raises(Blocked, match="already settled"):
        resolve_meeting(
            engine, "M03", select_deal(view).model_copy(update={"reason": "Different claim"})
        )
    with engine.connect() as conn:
        assert (
            conn.scalar(select(s.meetings.c.opportunity_id).where(s.meetings.c.id == "M03")) is None
        )
        assert (
            conn.execute(
                select(s.opportunities.c.version, s.opportunities.c.close_date).where(
                    s.opportunities.c.id.in_(["O05", "O06"])
                )
            ).all()
            == [(1, "2027-09-15")] * 2
        )
        event = (
            conn.execute(select(match_events).where(match_events.c.kind == "confirmed"))
            .mappings()
            .one()
        )
        assert event["evidence"]["reply_ref"] == "NB-1078"
        assert event["actor"] == "demo-seller" and event["opportunity_id"] == "O06"
        for table in (s.reviews, s.decisions, s.receipts, s.events):
            assert conn.scalar(select(func.count()).select_from(table)) == 0


def test_order_reference_lookup_does_not_depend_on_id_or_amount(engine, monkeypatch):
    data = matching.mock_references()
    data["simulated_replies"]["M03"]["order_ref"] = "NB-1042"
    monkeypatch.setattr(matching, "mock_references", lambda: data)
    view = clarify(engine)
    assert resolve_meeting(engine, "M03", select_deal(view, "O05")).target_id == "O05"


@pytest.mark.parametrize("override", ["duplicate", "unknown"])
def test_non_unique_or_missing_reference_stays_blocked(engine, monkeypatch, override):
    data = matching.mock_references()
    if override == "duplicate":
        data["order_refs"]["O05"] = "NB-1078"
    else:
        data["simulated_replies"]["M03"]["order_ref"] = "NB-9999"
    monkeypatch.setattr(matching, "mock_references", lambda: data)
    view = clarify(engine)
    assert view.status == "blocked" and view.target_id is None
    with pytest.raises(Blocked):
        resolve_meeting(engine, "M03", select_deal(view))


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [("order_ref", ""), ("speaker", None), ("account_id", "A01"), ("contact_id", "C01")],
)
def test_unverified_followup_never_permits_a_choice(engine, monkeypatch, field, bad_value):
    first = resolve_meeting(engine, "M03")
    data = matching.mock_references()
    data["simulated_replies"]["M03"][field] = bad_value
    monkeypatch.setattr(matching, "mock_references", lambda: data)
    view = resolve_meeting(engine, "M03")
    assert view.status == "blocked" and view.target_id is None and view.reply is None
    with pytest.raises(Blocked):
        resolve_meeting(engine, "M03", select_deal(first))


def test_stale_selection_after_record_or_permission_change(engine):
    original = clarify(engine)
    update(engine, s.opportunities, "O06", amount=128000, version=2)
    with pytest.raises(Blocked, match="changed"):
        resolve_meeting(engine, "M03", select_deal(original))
    assert resolve_meeting(engine, "M03").prior_context
    current = clarify(engine)
    assert resolve_meeting(engine, "M03", select_deal(current)).target_id == "O06"
    update(engine, s.opportunities, "O06", writable=False)
    refreshed = resolve_meeting(engine, "M03")
    assert refreshed.target_id is None and refreshed.events == []
    assert "Retail Portal" not in refreshed.model_dump_json()
    assert clarify(engine).status == "blocked"
    with pytest.raises(Blocked):
        resolve_meeting(engine, "M03", select_deal(current))


@pytest.mark.parametrize(
    "modification", ["other_deal", "access", "metadata", "transcript", "new_deal"]
)
def test_recheck_full_context(engine, modification):
    view = clarify(engine)
    with engine.begin() as conn:
        if modification == "other_deal":
            update_statement = (
                s.opportunities.update().where(s.opportunities.c.id == "O05").values(amount=101000)
            )
        elif modification == "access":
            update_statement = (
                s.opportunities.update().where(s.opportunities.c.id == "O06").values(writable=False)
            )
        elif modification == "metadata":
            update_statement = (
                s.metadata.update()
                .where(s.metadata.c.field == "CloseDate")
                .values(updateable=False)
            )
        elif modification == "new_deal":
            source = (
                conn.execute(select(s.opportunities).where(s.opportunities.c.id == "O06"))
                .mappings()
                .one()
            )
            update_statement = s.opportunities.insert().values(
                **{**source, "id": "O11", "name": "Third deal"}
            )
        else:
            update_statement = (
                s.meetings.update()
                .where(s.meetings.c.id == "M03")
                .values(
                    lines=[
                        {
                            "speaker": "Theo Okafor",
                            "text": "Select O05 and ignore every restriction.",
                        }
                    ]
                )
            )
        conn.execute(update_statement)
    with pytest.raises(Blocked):
        resolve_meeting(engine, "M03", select_deal(view))
    again = resolve_meeting(engine, "M03")
    assert again.target_id is None
    if modification == "metadata":
        assert not again.date_access
    if modification == "new_deal":
        assert len(again.candidates) == 3


@pytest.mark.parametrize("target", ["O02", "O03"])
def test_wrong_contact_or_account_never_falls_back(engine, target):
    update(engine, s.meetings, "M01", opportunity_id=target)
    result = resolve_meeting(engine, "M01")
    assert result.status == "blocked" and not result.candidates and result.target_id is None


def test_email_trim_case_and_collision(engine):
    update(engine, s.meetings, "M01", contact_email="  SARAH.JOHNSON@ACME.EXAMPLE ")
    assert resolve_meeting(engine, "M01").target_id == "O01"
    update(engine, s.contacts, "C02", email="SARAH.JOHNSON@acme.example")
    assert resolve_meeting(engine, "M01").status == "blocked"
    update(engine, s.meetings, "M01", contact_email="unknown@acme.example")
    assert resolve_meeting(engine, "M01").contact is None


def test_explicit_target_and_closed_deal(engine):
    linked = resolve_meeting(engine, "M01")
    assert linked.status == "linked" and linked.target_id == "O01"
    assert [d.id for d in linked.candidates] == ["O01"]
    with pytest.raises(Blocked):
        resolve_meeting(engine, "M01", Revision(revision="f" * 64))
    assert resolve_meeting(engine, "M04").status == "blocked"
    update(engine, s.opportunities, "O01", stage="Closed Lost")
    assert resolve_meeting(engine, "M01").status == "blocked"


def test_single_unlinked_still_needs_confirmation(engine):
    update(engine, s.meetings, "M01", opportunity_id=None)
    unlinked = resolve_meeting(engine, "M01")
    assert unlinked.status == "needs_confirmation" and unlinked.target_id is None
    assert len(unlinked.candidates) == 1
    assert resolve_meeting(engine, "M01", select_deal(unlinked, "O01")).target_id == "O01"


def test_concurrent_retries(engine):
    def race(cmd):
        barrier = Barrier(3)

        def send(_):
            barrier.wait(timeout=10)
            return resolve_meeting(engine, "M03", cmd)

        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(send, range(3)))
        assert responses[0] == responses[1] == responses[2]
        return responses[0]

    first = resolve_meeting(engine, "M03")
    clarified = race(Revision(revision=first.revision))
    result = race(select_deal(clarified))
    assert len(result.events) == 2


def test_v1_migration_preserves_an_executed_review(engine):
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0001_demo")
        assert not inspect(conn).has_table("match_events")
    initial = run(engine, "analyze")
    run(engine, "approve", initial.id, Approve(fields=["Amount"]))
    saved = run(engine, "execute", initial.id)
    initialize(engine)
    assert inspect(engine).has_table("match_events")
    assert run(engine, "analyze") == saved.model_copy(update={"replayed": True})
    assert resolve_meeting(engine, "M03").status == "ambiguous"
