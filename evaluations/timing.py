"""Time one successful seller journey through the local API on fresh fixtures."""

import asyncio
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from httpx import ASGITransport, AsyncClient

from meetingos.api import create_app
from meetingos.storage import local_engine

MEETING = {
    "title": "Northbank rollout",
    "contact_email": "theo.okafor@northbankfoods.example",
    "date": "2027-07-21",
    "timezone": "America/Chicago",
    "text": (
        "Theo Okafor: Legal confirmed October 22, 2027 for signing the rollout contract.\n"
        "Theo Okafor: Finance approved the contract value of USD 149,000."
    ),
}


async def journey(client: AsyncClient) -> None:
    async def post(path: str, payload: dict) -> dict:
        return (await client.post(path, json=payload)).raise_for_status().json()

    saved = await post("/api/meetings", MEETING)
    key = saved["id"]
    await post(
        f"/api/meetings/{key}/confirm",
        {"revision": saved["match"]["revision"], "opportunity_id": "O06", "order_ref": "NB-1078"},
    )
    query = f"?meeting={key}"
    view = (await client.get("/api/seller" + query)).raise_for_status().json()
    date = next(i for i in view["items"] if i["change"]["field"] == "CloseDate")
    review = await post(
        "/api/seller/decide" + query,
        {"field": "CloseDate", "action": "approve", "token": date["token"]},
    )
    plan = next(p for p in review["plans"] if p["task"] is None)
    result = await post("/api/seller/execute", {"case_id": key, "id": plan["id"]})
    final = (await client.get("/api/seller" + query)).raise_for_status().json()
    deal = final["deal"]
    if (
        result["status"] != "applied"
        or final["operations"] != [result]
        or (deal["id"], deal["version"], deal["amount"], deal["close_date"])
        != ("O06", 2, 126000, "2027-10-22")
    ):
        raise RuntimeError("Unexpected result. Discard this timing run.")


async def sample() -> float:
    with TemporaryDirectory() as root:
        engine = local_engine(Path(root) / "sample.sqlite3")
        try:
            app = create_app(engine)
            async with (
                app.router.lifespan_context(app),
                AsyncClient(
                    transport=ASGITransport(app=app), base_url="http://127.0.0.1"
                ) as client,
            ):
                start = perf_counter()
                await journey(client)
                return (perf_counter() - start) * 1000
        finally:
            engine.dispose()


async def main() -> None:
    await sample()
    times = sorted([await sample() for _ in range(30)])
    print("30 fresh SQLite journeys after one warm-up, 6 in-process API calls each.")
    for rank in (50, 95):
        print(f"p{rank} (nearest rank) {times[ceil(rank * len(times) / 100) - 1]:.1f} ms")
    print("Excludes setup, network, browser, human review and model inference.")


if __name__ == "__main__":
    asyncio.run(main())
