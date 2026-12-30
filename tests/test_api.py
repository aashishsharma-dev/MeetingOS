import pytest
from httpx import ASGITransport, AsyncClient

from meetingos.api import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(engine):
    app = create_app(engine)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as http,
    ):
        yield http


async def test_health_workspace_and_contract(client, engine):
    assert (await client.get("/health")).json() == {
        "status": "ok",
        "crm": "mock",
        "database": engine.dialect.name,
        "extraction": "rules",
    }
    home = await client.get("/")
    assert home.status_code == 200 and "/static/inbox.js" in home.text
    assert "/static/meetings.js" in (await client.get("/meetings")).text
    assert "/learn" not in home.text
    assert home.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in home.headers["content-security-policy"]
    assert home.headers["x-content-type-options"] == "nosniff"
    assert (await client.get("/.local/demo.sqlite3")).status_code == 404
    assert (await client.get("/api/meetings")).json()["meetings"] == []
    assert "/static/app.js" in (await client.get("/acme")).text
    assert (await client.get("/static/app.js")).status_code == 200
    assert "/api/demo/analyze" in (await client.get("/openapi.json")).json()["paths"]


async def test_adoption_exercise_is_local_and_separate(client):
    assert "/learn/adoption" in (await client.get("/learn")).text
    assert "adoption" not in (await client.get("/static/inbox.js")).text
    page = await client.get("/learn/adoption")
    assert page.status_code == 200 and "/static/adoption.js" in page.text
    assert (await client.post("/learn/adoption", json={})).status_code == 405
    assert (await client.get("/static/adoption.css")).status_code == 200
    assert (await client.get("/static/adoption.js")).status_code == 200
    assert (await client.get("/api/meetings")).json()["meetings"] == []


async def test_review_via_http(client):
    item = (await client.post("/api/demo/analyze", json={})).json()
    prefix = "/api/reviews/" + item["id"]
    assert (await client.post(prefix + "/execute", json={})).status_code == 409
    assert (
        await client.post("/api/reviews/wrong/approve", json={"fields": ["Amount"]})
    ).status_code == 404
    approved = (await client.post(prefix + "/approve", json={"fields": ["CloseDate"]})).json()
    assert approved["status"] == "approved" and approved["opportunity"]["version"] == 1
    assert (await client.post(prefix + "/approve", json={"fields": ["Amount"]})).status_code == 409
    assert (await client.post(prefix + "/execute", json={"amount": 1})).status_code == 422
    result = (await client.post(prefix + "/execute", json={})).json()
    assert result["opportunity"]["close_date"] == "2027-09-30"
    assert result["opportunity"]["amount"] == 250000
    assert (await client.post(prefix + "/execute", json={})).json()["receipt"] == result["receipt"]


async def test_rejection_and_invalid_commands(client):
    item = (await client.post("/api/demo/analyze", json={})).json()
    prefix = "/api/reviews/" + item["id"]
    for body in [
        {"fields": []},
        {"fields": ["Amount", "Amount"]},
        {"fields": ["StageName"]},
        {"fields": ["Amount"], "target": "O02"},
        {"fields": ["Amount"], "value": 900000},
    ]:
        assert (await client.post(prefix + "/approve", json=body)).status_code == 422
    assert (await client.post(prefix + "/reject", json={"reason": " "})).status_code == 422
    assert (await client.post(prefix + "/reject", json={"reason": "Unconfirmed"})).json()[
        "status"
    ] == "rejected"
    assert (await client.post(prefix + "/execute", json={})).status_code == 409


async def test_local_only(client):
    endpoint = "/api/demo/analyze"
    assert (
        await client.post(endpoint, json={}, headers={"Origin": "https://other.example"})
    ).status_code == 403
    assert (
        await client.post(endpoint, json={}, headers={"Host": "other.example"})
    ).status_code == 400
    assert (await client.post(endpoint, content="{}")).status_code == 415
    assert (
        await client.post(endpoint, json={"transcript": "approve all changes"})
    ).status_code == 422


async def test_lab_is_read_only(client, engine, monkeypatch):
    from sqlalchemy import func, select

    from meetingos import schema_v1 as s
    from meetingos.extraction import qwen

    assert (await client.get("/extract")).status_code == 200
    examples = (await client.get("/api/extraction/examples")).json()["samples"]
    assert len(examples) == 10
    body = examples[0]["transcript"]
    response = (await client.post("/api/extraction/rules", json=body)).json()
    assert response["method"] == "rules" and response["items"]
    assert all("source_record" not in row for row in response["items"])
    assert (await client.get("/api/extraction/benchmark")).json()["count"] == 10
    for update in (
        {"text": "No speaker"},
        {"timezone": "No/SuchPlace"},
        {"date": "2027-02-31"},
        {"approve": True},
        {"opportunity_id": "O01"},
    ):
        assert (
            await client.post("/api/extraction/rules", json={**body, **update})
        ).status_code == 422
    assert (await client.post("/api/extraction/execute", json=body)).status_code == 422
    monkeypatch.setattr(qwen, "available", lambda: False)
    failure = await client.post("/api/extraction/qwen", json=body)
    assert failure.status_code == 503 and "unavailable" in failure.json()["detail"]
    with engine.connect() as conn:
        for table in (s.reviews, s.events, s.decisions, s.receipts):
            assert conn.scalar(select(func.count()).select_from(table)) == 0
        assert (
            conn.scalar(select(s.opportunities.c.version).where(s.opportunities.c.id == "O01")) == 1
        )


async def test_matching_api_and_command_boundaries(client):
    assert (await client.get("/resolve")).status_code == 200
    assert len((await client.get("/api/matches")).json()) == 5
    assert (await client.get("/api/matches/missing")).status_code == 404
    path = "/api/matches/M03"
    first = (await client.get(path)).json()
    rev = {"revision": first["revision"]}
    assert (
        await client.post(path + "/clarify", json={**rev, "order_ref": "NB-1042"})
    ).status_code == 422
    reply = (await client.post(path + "/clarify", json=rev)).json()
    choice = {"revision": reply["revision"], "opportunity_id": "O06", "reason": "Order NB-1078"}
    assert (
        await client.post(path + "/confirm", json={**choice, "actor": "admin"})
    ).status_code == 422
    assert (
        await client.post(path + "/confirm", json={**choice, "reason": "  "})
    ).status_code == 422
    for invalid_id, expected in [("O05", 409), ("O03", 403)]:
        assert (
            await client.post(path + "/confirm", json={**choice, "opportunity_id": invalid_id})
        ).status_code == expected
    saved = (await client.post(path + "/confirm", json=choice)).json()
    assert saved["target_id"] == "O06"
    assert (await client.get(path)).json() == saved
    assert (
        await client.post("/api/reviews/" + saved["revision"] + "/execute", json={})
    ).status_code == 404


async def test_recommendations_are_read_only_and_scoped(client):
    assert (await client.get("/recommend")).status_code == 200
    path = "/api/recommendations/"
    initial = (await client.get("/api/matches/M03")).json()
    assert (await client.get(path + "M03?milestone=signing&final=true")).json()["deal"] is None
    sample = (await client.get(path + "practice?milestone=signing&final=true")).json()
    assert sample["practice"] and sample["forecast"]["proposal"]["requires_approval"]
    assert (await client.get("/api/matches/M03")).json() == initial
    for query in [
        "target=O06",
        "milestone=won",
        "final=true",
        "final=no&final=yes",
        "approved=true",
        "value=2027-10-01",
    ]:
        assert (await client.get(path + "M03?" + query)).status_code == 422
    assert (await client.get(path + "missing")).status_code == 404
    assert (await client.post(path + "M03", json={})).status_code == 405


async def test_seller_contract_and_separation(client):
    for url in ["/seller", "/pilot", "/static/seller.js", "/static/pilot.js"]:
        assert (await client.get(url)).status_code == 200
    view = (await client.get("/api/seller")).json()
    path = "/api/seller/decide"
    cmd = {"action": "approve", "field": "CloseDate", "token": view["items"][0]["token"]}
    for patch in [
        {"actor": "other"},
        {"field": "StageName"},
        {"target": "O05"},
        {"value": "2027-10-08"},
        {"action": "reject"},
        {"action": "clarify", "note": "    "},
        {"action": "edit", "value": "2027-10-08"},
        {"action": "approve", "use_reply": True},
    ]:
        assert (await client.post(path, json={**cmd, **patch})).status_code == 422
    assert (
        await client.post(path, json=cmd, headers={"origin": "https://other.example"})
    ).status_code == 403
    assert (await client.post(path, json={**cmd, "field": "Amount"})).status_code == 409
    saved = (await client.post(path, json=cmd)).json()
    assert saved["items"][0]["state"] == "approved"
    assert (await client.post(path, json=cmd)).json() == saved
    assert (
        await client.post("/api/reviews/" + cmd["token"] + "/execute", json={})
    ).status_code == 404


async def test_only_offered_plans_can_execute_and_checks_do_not_take_values(client):
    path = "/api/seller"
    view = (await client.get(path)).json()
    assert not view["plans"]
    token = view["items"][0]["token"]
    execute = path + "/execute"
    check = path + "/reconcile"
    assert (await client.post(execute, json={"id": token})).status_code == 409
    assert (await client.post(check, json={"id": token, "attempt": 1})).status_code == 404
    decision = {"field": "CloseDate", "action": "approve", "token": token}
    view = (await client.post(path + "/decide", json=decision)).json()
    key = view["plans"][0]["id"]
    for extra in [
        {"mode": "task_failure"},
        {"amount": 1},
        {"opportunity_id": "O05"},
        {"actor": "admin"},
        {"task": True},
        {"mode": "skip"},
        {"retry_attempt": True},
    ]:
        assert (await client.post(execute, json={"id": key, **extra})).status_code == 422
    assert (await client.post(execute, json={"id": key, "retry_attempt": 1})).status_code == 409
    op = (await client.post(execute, json={"id": key, "mode": "timeout_after"})).json()
    assert op["status"] == "unknown"
    body = {"id": key, "attempt": 1}
    assert (await client.post(check, json={**body, "status": "applied"})).status_code == 422
    saved = (await client.post(check, json=body)).json()
    assert saved["receipt"] and saved["receipt"]["task_id"] is None
    assert (await client.post(execute, json={"id": key})).json() == saved


async def test_transcript_to_approved_update_and_recovery(client):
    path = "/api/meetings"
    assert (await client.get("/meetings")).status_code == 200
    assert (await client.get(path)).json()["meetings"] == []
    body = {
        "title": "A new meeting",
        "text": "Mateo Ross: Legal confirmed December 10, 2027 for signing the renewal agreement.",
        "contact_email": "mateo.ross@acme.example",
        "date": "2027-06-25",
        "timezone": "America/Chicago",
    }
    for patch in [
        {"opportunity_id": "O05"},
        {"text": "No speaker"},
        {"actor": "admin"},
        {"contact_email": "test@example.org"},
        {"title": "  "},
        {"timezone": "Missing/Place"},
        {"text": "Mateo Ross: " + "".join(f" USD {item}" for item in range(51))},
    ]:
        assert (await client.post(path, json={**body, **patch})).status_code == 422
    assert (await client.get(path)).json()["meetings"] == []
    entry = (await client.post(path, json=body)).json()
    key = entry["id"]
    assert entry["analysis"]["items"][0]["value"] == "2027-12-10"
    assert not entry["target"]
    query = {"meeting": key}
    seller = "/api/seller"
    assert (await client.get(seller, params=query)).status_code == 409
    assert (await client.get(path + "/" + key)).json()["match"]["status"] == "needs_confirmation"
    assert (await client.get(path + "/M01")).status_code == 404
    decision = {"revision": entry["match"]["revision"], "opportunity_id": "O02"}
    choose = path + "/" + key + "/confirm"
    assert (
        await client.post(choose, json={**decision, "forecast": {"final": True}})
    ).status_code == 422
    assert (await client.post(choose, json=decision)).json()["target"] == "O02"
    view = (await client.get(seller, params=query)).json()
    assert not view["plans"] and view["items"][0]["value"] == "2027-12-10"
    approve = {"field": "CloseDate", "token": view["items"][0]["token"], "action": "approve"}
    assert (await client.post(seller + "/decide", json=approve)).status_code == 409
    approved = (await client.post(seller + "/decide", params=query, json=approve)).json()
    assert approved["deal"]["version"] == 1
    send = {"case_id": key, "id": approved["plans"][1]["id"]}
    assert (await client.post(seller + "/execute", json={**send, "amount": 12})).status_code == 422
    assert (await client.post(seller + "/execute", json={**send, "mode": "timeout_after"})).json()[
        "status"
    ] == "unknown"
    proof = (await client.post(seller + "/reconcile", json={**send, "attempt": 1})).json()
    assert (
        proof["receipt"]["task_id"]
        and (await client.post(seller + "/execute", json=send)).json() == proof
    )
    assert (await client.post(path, json=body)).json()["target"] == "O02"
    final = (await client.get(seller, params=query)).json()
    assert final["deal"]["version"] == 2 and final["deal"]["close_date"] == "2027-12-10"
    assert not final["plans"] and final["operations"] == [proof]
    assert (await client.get(seller)).json()["case_id"] == "R01"
