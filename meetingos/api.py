"""Loopback FastAPI surface for a single synthetic reviewer."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine, select
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import schema_v1 as s
from . import workday
from .domain import Approve, Blocked, Empty, Reject, Review
from .extraction.web import router as extraction_router
from .matching_api import router as matching_router
from .recommendation_api import router as recommendation_router
from .seller_api import router as seller_router
from .storage import initialize, local_engine
from .workflow import run

WEB = Path(__file__).parent / "web"


def create_app(database: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = database if database is not None else local_engine()
        logger = logging.getLogger("meetingos")
        handler = logging.StreamHandler()
        previous_level = logger.level
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        try:
            initialize(engine)
            app.state.engine = engine
            with workday.session(engine, temporary=database is not None) as day:
                app.state.workday = day
                yield
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous_level)
            if database is None:
                engine.dispose()

    app = FastAPI(
        title="MeetingOS · local simulation",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def browser_boundary(request: Request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and origin != str(request.base_url).rstrip("/"):
                return JSONResponse({"detail": "Use the local workspace."}, status_code=403)
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "JSON required."}, status_code=415)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(Blocked)
    async def denied(request: Request, exc: Blocked):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        if request.url.path == "/api/meetings":
            return JSONResponse(
                {
                    "detail": "Use a title, a .example email, a valid date and time zone, and up to 20 lines of Speaker: dialogue (2,400 characters)."
                },
                status_code=422,
            )
        if request.url.path.startswith("/api/extraction/"):
            message = (
                "Use a valid date, IANA time zone and 1–20 speaker lines (2,400 characters total)."
            )
            for error in exc.errors():
                location = error.get("loc", ())
                if "text" in location:
                    message = "Use 1–20 lines of Speaker: words. Limit each turn to 600 characters and the input to 2,400."
                    break
                if "timezone" in location:
                    message = "Use a time zone such as America/New_York."
                    break
            return JSONResponse({"detail": message}, status_code=422)
        return JSONResponse(
            {"detail": "Invalid selection, reason or request format."}, status_code=422
        )

    app.include_router(extraction_router)
    app.include_router(matching_router)
    app.include_router(recommendation_router)
    app.include_router(seller_router)
    app.include_router(workday.router)
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/learn/adoption", include_in_schema=False)
    def adoption():
        return FileResponse(WEB / "adoption.html")

    @app.get("/acme", include_in_schema=False)
    def workspace():
        return FileResponse(WEB / "index.html")

    @app.get("/health")
    def health() -> dict[str, str]:
        with app.state.engine.connect() as conn:
            conn.execute(select(s.meetings.c.id).where(s.meetings.c.id == "M01")).scalar_one()
        return {
            "status": "ok",
            "crm": "mock",
            "extraction": "rules",
            "database": app.state.engine.dialect.name,
        }

    @app.post("/api/demo/analyze")
    def analyze(body: Empty) -> Review:
        return run(app.state.engine, "analyze")

    @app.post("/api/reviews/{key}/approve")
    def approve(key: str, body: Approve) -> Review:
        return run(app.state.engine, "approve", key, body)

    @app.post("/api/reviews/{key}/reject")
    def reject(key: str, body: Reject) -> Review:
        return run(app.state.engine, "reject", key, body)

    @app.post("/api/reviews/{key}/execute")
    def execute(key: str, body: Empty) -> Review:
        return run(app.state.engine, "execute", key)

    return app


app = create_app()
