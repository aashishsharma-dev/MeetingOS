"""A rehearsal must never consume a prior review or touch a saved workspace."""

import asyncio
from pathlib import Path

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from evaluations.timing import journey
from meetingos import showcase


def test_fresh_practice_twice(monkeypatch):
    paths = []

    async def rehearse(app: FastAPI):
        async with (
            app.router.lifespan_context(app),
            AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as client,
        ):
            path = Path(app.state.engine.url.database)
            assert path.name == "practice.sqlite3"
            assert path.parent.name.startswith("meetingos-rehearsal-")
            assert (await client.get("/api/meetings")).json()["meetings"] == []
            paths.append(path)
            await journey(client)

    def start(app: FastAPI, **options):
        assert options == {"host": "127.0.0.1", "port": 8024, "access_log": False}
        asyncio.run(rehearse(app))

    monkeypatch.setattr(showcase.uvicorn, "run", start)
    for _ in range(2):
        showcase.main()
        assert not paths[-1].exists()
    assert paths[0] != paths[1]
