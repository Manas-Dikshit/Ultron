"""Ultron - Brain Signal Intelligence Platform - Main FastAPI Application"""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .core.config import (
    BASE_DIR, HOST, PORT, DEBUG, API_V1_PREFIX,
    MAX_UPLOAD_SIZE, ALLOWED_EXTENSIONS,
    MAX_RECORDING_DURATION, MAX_CHANNELS,
    SESSION_TIMEOUT_MINUTES, TEMP_FILE_EXPIRY_MINUTES,
    CORS_ORIGINS, MODELS_AVAILABLE
)
from .ingestion import router as ingestion_router
from .preprocessing import router as preprocessing_router
from .analysis import router as analysis_router
from .models import router as models_router
from .reporting import router as reporting_router

# Create directories
BASE_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Initialize FastAPI app
app = FastAPI(
    title="Ultron - Brain Signal Intelligence Platform",
    description="A fully functional, research-grade computational neuroscience and brain signal intelligence platform",
    version="0.1.0",
    docs_url=f"{API_V1_PREFIX}/docs",
    redoc_url=f"{API_V1_PREFIX}/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(ingestion_router, prefix=API_V1_PREFIX)
app.include_router(preprocessing_router, prefix=API_V1_PREFIX)
app.include_router(analysis_router, prefix=API_V1_PREFIX)
app.include_router(models_router, prefix=API_V1_PREFIX)
app.include_router(reporting_router, prefix=API_V1_PREFIX)

# Serve static files (frontend build)
frontend_dist = BASE_DIR / ".." / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dist)), name="static")


@app.get("/")
async def root():
    """Root endpoint - serve frontend or info."""
    frontend_index = frontend_dist / "index.html" if frontend_dist.exists() else None
    if frontend_index and frontend_index.exists():
        return FileResponse(str(frontend_index))
    return {
        "name": "Ultron",
        "tagline": "Decode the electrical language of the brain.",
        "version": "0.1.0",
        "status": "initializing",
        "message": "Upload an EEG recording to begin analysis"
    }


@app.get(f"{API_V1_PREFIX}/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "ultron-backend",
        "version": "0.1.0"
    }


@app.get(f"{API_V1_PREFIX}/capabilities")
async def capabilities():
    """Get platform capabilities."""
    return {
        "supported_formats": [
            ".edf", ".edf+", ".bdf", ".csv",
            ".fif", ".vhdr", ".eeg", ".vmrk", ".set", ".fdt", ".mat"
        ],
        "analysis_modules": [
            "signal_quality",
            "preprocessing",
            "frequency_analysis",
            "time_frequency",
            "connectivity",
            "spatial visualization",
            "statistical_analysis",
            "event_related",
            "ml_prediction",
            "anomaly_detection"
        ],
        "ml_models_available": MODELS_AVAILABLE,
        "supported_bands": list(FREQUENCY_BANDS.values()) if 'FREQUENCY_BANDS' in dir() else [],
        "max_recording_duration": MAX_RECORDING_DURATION,
        "max_channels": MAX_CHANNELS,
        "max_upload_size": MAX_UPLOAD_SIZE
    }


@app.get(f"{API_V1_PREFIX}/")
async def api_info():
    """API information endpoint."""
    return {
        "name": "Ultron API",
        "version": "0.1.0",
        "docs": f"/{API_V1_PREFIX}/docs",
        "endpoints": {
            "recordings": f"/{API_V1_PREFIX}/recordings",
            "health": f"/{API_V1_PREFIX}/health",
            "capabilities": f"/{API_V1_PREFIX}/capabilities",
        }
    }

