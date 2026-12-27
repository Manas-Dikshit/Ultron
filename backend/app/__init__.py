"""Ultron - Brain Signal Intelligence Platform - FastAPI application."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .core.config import (
    ALLOWED_EXTENSIONS, API_V1_PREFIX, CORS_ORIGINS, FREQUENCY_BANDS,
    MAX_CHANNELS, MAX_RECORDING_DURATION, MAX_TOTAL_SAMPLES, MAX_UPLOAD_SIZE,
    SESSION_TIMEOUT_MINUTES, ULTRON_VERSION,
)
from .core.native import native_info
from .core.store import jobs, sessions
from .analysis.router import router as analysis_router
from .ingestion.router import router as ingestion_router
from .models.router import router as models_router
from .preprocessing.router import router as preprocessing_router
from .reporting.router import router as reporting_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    jobs.shutdown()
    sessions.shutdown()


app = FastAPI(
    title="Ultron - Brain Signal Intelligence Platform",
    description="Research-grade computational neuroscience and EEG signal analysis API. "
                "All results are computed from uploaded recordings; no database or external API required.",
    version=ULTRON_VERSION,
    docs_url=f"{API_V1_PREFIX}/docs",
    redoc_url=f"{API_V1_PREFIX}/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(ingestion_router, prefix=API_V1_PREFIX)
app.include_router(preprocessing_router, prefix=API_V1_PREFIX)
app.include_router(analysis_router, prefix=API_V1_PREFIX)
app.include_router(models_router, prefix=API_V1_PREFIX)
app.include_router(reporting_router, prefix=API_V1_PREFIX)


class _CanonicalSlashMiddleware:
    """Resolve trailing-slash differences internally instead of issuing redirects.

    Next.js rewrites strip trailing slashes from `:path*` captures, while some
    FastAPI routers declare trailing slashes. A 307 redirect across the proxy
    would expose the internal backend host to the browser and break POST bodies
    in some clients, so normalize the ASGI scope path before routing instead.
    """

    def __init__(self, app, canonical_paths: set[str]):
        self.app = app
        self.canonical_paths = canonical_paths

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = scope.get("path", "")
            if path not in self.canonical_paths:
                candidates = (path.rstrip("/") + "/", path.rstrip("/"))
                for candidate in candidates:
                    if candidate in self.canonical_paths:
                        scope = dict(scope, path=candidate)
                        break
        await self.app(scope, receive, send)


@app.get("/")
async def root():
    return {
        "name": "Ultron",
        "tagline": "Decode the electrical language of the brain.",
        "version": ULTRON_VERSION,
        "api_docs": f"{API_V1_PREFIX}/docs",
        "status": "operational",
    }


@app.get(f"{API_V1_PREFIX}/health")
async def health():
    return {
        "status": "healthy",
        "service": "ultron-backend",
        "version": ULTRON_VERSION,
        "native_engine": native_info(),
        "store": sessions.stats(),
    }


@app.get(f"{API_V1_PREFIX}/capabilities")
async def capabilities():
    from .analysis.engine import _ANALYSES
    from .models.registry import registry
    return {
        "version": ULTRON_VERSION,
        "supported_formats": sorted(ALLOWED_EXTENSIONS),
        "primary_formats": [".edf", ".edf+", ".bdf", ".csv"],
        "analysis_modules": sorted(set(["overview", "quality"] + list(_ANALYSES.keys()))),
        "frequency_bands_hz": {k: list(v) for k, v in FREQUENCY_BANDS.items()},
        "ml_models": registry.describe(),
        "native_engine": native_info(),
        "limits": {
            "max_upload_mb": MAX_UPLOAD_SIZE // (1024 * 1024),
            "max_duration_sec": MAX_RECORDING_DURATION,
            "max_channels": MAX_CHANNELS,
            "max_total_samples": MAX_TOTAL_SAMPLES,
            "session_timeout_min": SESSION_TIMEOUT_MINUTES,
        },
        "privacy": "In-memory session state and temporary numerical files only; no database, telemetry or external APIs.",
    }


@app.get(f"{API_V1_PREFIX}/session")
async def session_info():
    from .core.http import get_session
    s = get_session(None, None, create=True)
    return {"session_id": s.session_id, "timeout_minutes": SESSION_TIMEOUT_MINUTES,
            "store": sessions.stats()}


app.router.redirect_slashes = False
app.add_middleware(
    _CanonicalSlashMiddleware,
    canonical_paths=set(app.openapi()["paths"].keys()),
)

# Optional static serving of a Next.js export when present
frontend_out = __import__("pathlib").Path(__file__).resolve().parent.parent.parent / "frontend" / "out"
if frontend_out.exists() and (frontend_out / "index.html").exists():
    if (frontend_out / "_next").exists():
        app.mount("/_next", StaticFiles(directory=str(frontend_out / "_next")), name="next-static")
