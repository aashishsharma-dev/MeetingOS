"""Read-only policy simulations. No writes or approvals on this router."""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from . import ROOT
from .domain import Blocked
from .forecast import ForecastPolicy, Milestone
from .recommendations import Preview, practice, preview

router = APIRouter()


@router.get("/recommend", include_in_schema=False)
def workspace():
    return FileResponse(ROOT / "meetingos/web/recommend.html")


@router.get("/api/recommendations/{scenario}")
def recommendations(
    request: Request, scenario: str, milestone: Milestone = "unknown", final: bool = False
) -> Preview:
    if set(request.query_params) - {"milestone", "final"} or any(
        len(request.query_params.getlist(k)) != 1 for k in request.query_params
    ):
        raise Blocked("Only the milestone and final-signature assumptions are accepted.", 422)
    if final and milestone != "signing":
        raise Blocked("The final signature assumption applies only to a signing policy.", 422)
    policy = ForecastPolicy(milestone=milestone, final=final)
    if scenario == "practice":
        return practice(policy)
    return preview(request.app.state.engine, scenario, policy)
