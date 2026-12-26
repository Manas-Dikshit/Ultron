"""Ultron - Brain Signal Intelligence Platform - Ingestion Router"""

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
import os
import asyncio
import tempfile
import shutil
import json

from ..core.config import (
    BASE_DIR, DATA_DIR, TEMP_DIR, MAX_UPLOAD_SIZE,
    ALLOWED_EXTENSIONS, MAX_RECORDING_DURATION, MAX_CHANNELS,
    FREQUENCY_BANDS
)
from .edf_reader import read_edf, is_valid_edf
from .csv_reader import read_csv_recording, is_valid_csv
from ..core.types import RecordingMetadata

router = APIRouter(prefix="/recordings", tags=["recordings"])

# In-memory storage for recordings (per-session)
recordings_db: Dict[str, RecordingMetadata] = {}


def get_file_extension(filename: str) -> str:
    """Get lowercase file extension."""
    return os.path.splitext(filename)[1].lower()


def is_allowed_file(filename: str) -> bool:
    """Check if file extension is allowed."""
    ext = get_file_extension(filename)
    return ext in ALLOWED_EXTENSIONS


@router.post("/")
async def upload_recording(
    file: UploadFile = File(...),
    session_id: str = "default"
):
    """Upload an EEG recording file.

    Supported formats: EDF, EDF+, BDF, CSV
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    if not is_allowed_file(file.filename):
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=f"File type not supported. Allowed: {allowed}"
        )

    # Check file size
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum: {MAX_UPLOAD_SIZE // (1024*1024)}MB"
        )

    # Save to temporary file
    file_ext = get_file_extension(file.filename)
    with tempfile.NamedTemporaryFile(
        suffix=file_ext, delete=False, dir=str(TEMP_DIR)
    ) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # Parse based on file type
        if file_ext in {".edf", ".edf+"}:
            metadata, channels, signal_data = read_edf(tmp_path)
        elif file_ext == ".bdf":
            metadata, channels, signal_data = read_edf(tmp_path)  # BDF supported via EDF reader
        elif file_ext == ".csv":
            metadata, channels, signal_data = read_csv_recording(tmp_path, file.filename)
        else:
            # For other formats, attempt basic read
            raise HTTPException(
                status_code=400,
                detail=f"Parsing not yet implemented for {file_ext}"
            )

        # Validate metadata
        if metadata is None:
            raise HTTPException(status_code=400, detail="Failed to extract metadata from file")

        # Create recording metadata
        metadata.recording_id = len(recordings_db) + 1
        metadata.file_path = tmp_path
        metadata.file_origin = file.filename
        metadata.session_id = session_id

        # Store in database
        recordings_db[session_id] = metadata

        # Clean up temp file (keep for session)
        # os.unlink(tmp_path)

        return {
            "recording_id": metadata.recording_id,
            "metadata": metadata.dict(),
            "message": "Recording uploaded and parsed successfully",
            "channels_available": len(channels),
            "sampling_frequency": metadata.sampling_frequency,
            "recording_duration": metadata.recording_duration
        }

    except HTTPException:
        # Clean up on error
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise
    except Exception as e:
        # Clean up on unexpected error
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/")
async def list_recordings(session_id: str = "default"):
    """List recordings for a session."""
    if session_id in recordings_db:
        return {
            "recordings": [recordings_db[session_id].dict()],
            "count": 1
        }
    return {"recordings": [], "count": 0}


@router.get("/{recording_id}")
async def get_recording(
    recording_id: int,
    session_id: str = "default"
):
    """Get a specific recording by ID."""
    # Search through all sessions
    for sid, rec in recordings_db.items():
        if rec.recording_id == recording_id:
            return rec.dict()
    raise HTTPException(status_code=404, detail="Recording not found")


@router.delete("/{recording_id}")
async def delete_recording(
    recording_id: int,
    background_tasks: BackgroundTasks,
    session_id: str = "default"
):
    """Delete a recording and cleanup resources."""
    for sid, rec in list(recordings_db.items()):
        if rec.recording_id == recording_id:
            # Remove temp file
            if rec.file_path and os.path.exists(rec.file_path):
                background_tasks.add_task(os.unlink, rec.file_path)
            
            # Remove from database
            del recordings_db[sid]
            
            return {
                "status": "deleted",
                "recording_id": recording_id,
                "message": "Recording removed successfully"
            }
    
    raise HTTPException(status_code=404, detail="Recording not found")