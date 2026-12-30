"""End-of-meeting delivery, separate practice data and seller controls."""

import pytest
from alembic import command as migrations
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect, select

from meetingos import ROOT
from meetingos import execution as ex
from meetingos import schema_v1 as db
from meetingos.api import create_app
from meetingos.domain import Blocked
from meetingos.seller_demo import command
from meetingos.storage import initialize
from meetingos.workday import Choice, Completion, Workday


@pytest.fixture
def anyio_backend():
    return "asyncio"


def northbank(engine):
    with engine.connect() as conn:
        row = conn.execute(select(db.opportunities).where(db.opportunities.c.id == "O06")).one()
        return row.version, row.amount, row.close_date, row.budget_confirmed


@pytest.mark.anyio
async def test_inbox_to_one_approved_field_leaves_labs_untouched(engine):
    app = create_app(engine)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as client,
    ):
        seller = app.state.workday.engine
        assert seller is not engine
        assert "Practice workspace" in (await client.get("/learn")).text
        data = (await client.get("/api/workday")).json()
        cards = data["meetings"]
        assert data["seller"] == "Avery Brooks" and len(cards) == 5
        assert sum(bool(m["fields"]) for m in cards) == 3
        assert sum(len(m["followups"]) for m in cards) == 4
        first = cards[0]
        assert first["order"] == "NB-1078"
        assert {d["id"] for d in first["match"]["candidates"]} == {"O05", "O06"}
        base = "/api/workday/" + first["id"]
        choice = {"opportunity_id": "O05", "revision": first["match"]["revision"]}
        assert (await client.post(base + "/confirm", json=choice)).status_code == 409
        forged = dict(choice, order_ref="NB-1042")
        assert (await client.post(base + "/confirm", json=forged)).status_code == 422
        choice["opportunity_id"] = "O06"

        async def send(action, body):
            response = await client.post(base + "/" + action, json=body)
            assert response.status_code == 200
            return response.json()["meetings"][0]

        match = await send("confirm", choice)
        item = next(i for i in match["review"]["items"] if i["change"]["field"] == "Amount")
        card = await send(
            "decide", {"field": "Amount", "action": "approve", "token": item["token"]}
        )
        assert northbank(seller) == northbank(engine) == (1, 126000, "2027-09-15", False)
        (plan,) = card["review"]["plans"]
        assert [f["field"] for f in plan["changes"]] == ["Amount"]
        for extra in ({"mode": "timeout_after"}, {"amount": 1}):
            response = await client.post(base + "/apply", json={"id": plan["id"], **extra})
            assert response.status_code == 422
        saved = await send("apply", {"id": plan["id"]})
        assert (await send("apply", {"id": plan["id"]})) == saved
        (op,) = saved["review"]["operations"]
        assert op["receipt"]["after_version"] == 2 and not op["receipt"]["task_id"]
        assert northbank(seller) == (2, 149000, "2027-09-15", False)
        assert northbank(engine) == (1, 126000, "2027-09-15", False)
        assert (await client.get("/api/meetings")).json()["meetings"] == []
        assert (await client.get("/api/seller")).json()["deal"]["version"] == 1
        assert (
            await client.post("/api/workday/R01/apply", json={"id": plan["id"]})
        ).status_code == 404
        done = await send("followup", {"line": 5, "completed": True})
        assert done["followups"][0]["completed"]
        assert done["review"]["operations"] == [op]


def approved(day):
    card = day.snapshot()["meetings"][0]
    key = card["id"]
    day.confirm(key, Choice(opportunity_id="O06", revision=card["match"].revision))
    view = ex.console(day.engine, case_id=key)
    return ex.console(day.engine, command(view, "Amount", "approve"), case_id=key)


def test_upgrade_redelivery_and_personal_action_items(engine):
    view = approved(Workday(engine))
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        migrations.downgrade(cfg, "0004_execution")
        assert not inspect(conn).has_table("completed_followups")
    initialize(engine)
    day = Workday(engine)
    assert day.snapshot()["meetings"][0]["review"] == view
    with pytest.raises(Blocked):
        day.complete(view.case_id, Completion(line=2, completed=True))
    for _ in range(2):
        day.complete(view.case_id, Completion(line=5, completed=True))
    restarted = Workday(engine)
    cards = restarted.snapshot()["meetings"]
    assert len(cards) == 5 and cards[0]["followups"][0]["completed"]
    restarted.complete(view.case_id, Completion(line=5, completed=False))
    assert not restarted.snapshot()["meetings"][0]["followups"][0]["completed"]
    assert northbank(engine) == (1, 126000, "2027-09-15", False)


def test_access_loss_masks_detail_but_keeps_recovery_available(engine):
    day = Workday(engine)
    view = approved(day)
    op = ex.submit(
        engine, ex.Submit(id=view.plans[0].id, case_id=view.case_id, mode="timeout_after")
    )
    with engine.begin() as conn:
        conn.execute(
            db.opportunities.update().where(db.opportunities.c.id == "O06").values(writable=False)
        )
    first, second, *_ = day.snapshot()["meetings"]
    assert first["error"] and not first["followups"] and "review" not in first
    assert "lines" not in first and "lines" in second
    with pytest.raises(Blocked):
        day.complete(view.case_id, Completion(line=5, completed=True))
    assert first["pending_operation"] == {"id": op.plan.id, "attempt": 1}
    proof = ex.reconcile(engine, ex.Check(case_id=view.case_id, **first["pending_operation"]))
    assert proof.receipt.after_version == 2
    assert not day.snapshot()["meetings"][0]["pending_operation"]
