"""FastAPI application entry point."""

import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from causaltwin import __version__
from causaltwin.api import learned
from causaltwin.api.live import router as live_router
from causaltwin.api.routes import router
from causaltwin.config import get_settings

settings = get_settings()
log = logging.getLogger("causaltwin.api")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Optional background warm-up of the live-session model (WARMUP=full|fast|both).
    learned.warm_up(settings.warmup)
    yield


app = FastAPI(title=settings.app_name, version=__version__, lifespan=lifespan)

# The dashboard sends no cookies, so credentials are only allowed for an explicit origin list
# (browsers reject credentials with a wildcard). CORS_ORIGIN_REGEX admits e.g. every Vercel
# deployment URL of a hosted dashboard.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials="*" not in settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    """Any unexpected error becomes a JSON 500 with an id that matches the server log."""
    error_id = uuid.uuid4().hex[:8]
    log.exception("Unhandled error %s on %s %s", error_id, request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"Internal error while handling {request.url.path} (error id {error_id})",
            "error_id": error_id,
            "type": type(exc).__name__,
        },
    )


@app.get("/api/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": __version__,
        "narration_mode": settings.narration_mode,
        "models": learned.status(),
    }


app.include_router(router)
app.include_router(live_router)
