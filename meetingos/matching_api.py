"""Server-side opportunity matching for saved synthetic meetings only."""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from sqlalchemy import select

from . import ROOT
from . import schema_v1 as s
from .matching import Match, Revision, Selection, resolve_meeting

router = APIRouter()


@router.get("/resolve", include_in_schema=False)
def workspace():
    return FileResponse(ROOT / "meetingos/web/resolve.html")


@router.get("/api/matches")
def meetings(request: Request) -> list[dict[str, str]]:
    with request.app.state.engine.connect() as conn:
        rows = conn.execute(
            select(s.meetings.c.id, s.meetings.c.title)
            .where(s.meetings.c.id.like("M%"))
            .order_by(s.meetings.c.id)
        )
        return [dict(row) for row in rows.mappings()]


@router.get("/api/matches/{meeting_id}")
def match(request: Request, meeting_id: str) -> Match:
    return resolve_meeting(request.app.state.engine, meeting_id)


@router.post("/api/matches/{meeting_id}/clarify")
def clarify(request: Request, meeting_id: str, body: Revision) -> Match:
    return resolve_meeting(request.app.state.engine, meeting_id, body)


@router.post("/api/matches/{meeting_id}/confirm")
def confirm(request: Request, meeting_id: str, body: Selection) -> Match:
    return resolve_meeting(request.app.state.engine, meeting_id, body)
