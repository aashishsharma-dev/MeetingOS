"""The seller workspace. Only an exact approved local plan can be dispatched."""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from . import ROOT, execution, intake
from .seller import Decision

router = APIRouter()


@router.get("/seller", include_in_schema=False)
def workspace():
    return FileResponse(ROOT / "meetingos/web/seller.html")


@router.get("/pilot", include_in_schema=False)
def pilot():
    return FileResponse(ROOT / "meetingos/web/pilot.html")


@router.get("/api/seller")
def get_review(request: Request, meeting: str | None = None) -> execution.Console:
    return execution.console(request.app.state.engine, case_id=meeting)


@router.post("/api/seller/decide")
def decide(request: Request, body: Decision, meeting: str | None = None) -> execution.Console:
    return execution.console(request.app.state.engine, body, case_id=meeting)


@router.post("/api/seller/execute")
def execute(request: Request, body: execution.Submit) -> execution.Operation:
    return execution.submit(request.app.state.engine, body)


@router.post("/api/seller/reconcile")
def check(request: Request, body: execution.Check) -> execution.Operation:
    return execution.reconcile(request.app.state.engine, body)


@router.get("/meetings", include_in_schema=False)
def meetings():
    return FileResponse(ROOT / "meetingos/web/meetings.html")


@router.get("/api/meetings")
def directory(request: Request):
    return intake.directory(request.app.state.engine)


@router.post("/api/meetings")
def save(request: Request, body: intake.Intake) -> intake.IntakeResult:
    return intake.open_meeting(request.app.state.engine, body)


@router.get("/api/meetings/{key}")
def resume(request: Request, key: str) -> intake.IntakeResult:
    return intake.open_meeting(request.app.state.engine, key)


@router.post("/api/meetings/{key}/confirm")
def confirm(request: Request, key: str, body: intake.Confirm) -> intake.IntakeResult:
    return intake.open_meeting(request.app.state.engine, key, body)
