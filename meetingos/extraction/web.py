"""Standalone HTTP surface for the lab. It never receives a database connection."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import ValidationError

from meetingos import ROOT

from . import qwen
from .contracts import Analysis, Method, Transcript, examples
from .pipeline import analyze

router = APIRouter()


@router.get("/extract", include_in_schema=False)
def workspace():
    return FileResponse(ROOT / "meetingos/web/extract.html")


@router.get("/api/extraction/examples")
def sources() -> dict:
    return {"samples": examples(), "qwen_configured": qwen.available()}


@router.get("/api/extraction/benchmark")
def benchmark():
    """Static results of the labeled, synthetic run. Live predictions never consult them."""
    return FileResponse(ROOT / "evaluations/runs/report.json", media_type="application/json")


@router.post("/api/extraction/{method}")
def extract(method: Method, body: Transcript) -> Analysis:
    try:
        return analyze(body, method)
    except qwen.LocalError as exc:
        raise HTTPException(503, str(exc)) from None
    except ValidationError:
        raise HTTPException(
            422, "Too many mentions. Split the transcript into smaller parts."
        ) from None
