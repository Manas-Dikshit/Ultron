"""Ultron - Brain Signal Intelligence Platform - Preprocessing Router"""

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any

from ...core.config import BASE_DIR
from ...preprocessing.engine import PreprocessingEngine
from ...core.types import PreprocessingConfig, ProcessingStep, ChannelInfo, RecordingMetadata

router = APIRouter(prefix="/recordings", tags=["preprocessing"])

# In-memory storage for preprocessing states
preprocessing_states: Dict[int, PreprocessingEngine] = {}


@router.post("/{recording_id}/preprocess")
async def preprocess_recording(
    recording_id: int,
    config_dict: Dict[str, Any],
    background_tasks: BackgroundTasks
):
    """Apply preprocessing to a recording.
    
    Config example:
    {
        "steps": [
            {"step_type": "highpass", "parameters": {"lowcut": 1.0}},
            {"step_type": "notch", "parameters": {"frequency": 50.0}},
            {"step_type": "lowpass", "parameters": {"highcut": 40.0}},
            {"step_type": "resample", "parameters": {"new_sampling_rate": 250}}
        ]
    }
    """
    # Find the recording
    from ...ingestion.router import recordings_db
    
    recording = None
    for sid, rec in recordings_db.items():
        if rec.recording_id == recording_id:
            recording = rec
            break
    
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    
    # Get signal data (in a real implementation, this would load from file)
    # For now, we'll create a basic engine
    signal_data = np.random.randn(recording.n_channels, max(1, recording.sampling_frequency * 30))  # 30 seconds
    
    # Parse config
    try:
        config = PreprocessingConfig(**config_dict)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid preprocessing config: {e}")
    
    # Create preprocessing engine
    engine = PreprocessingEngine(
        signal_data=signal_data,
        sampling_rate=recording.sampling_frequency,
        config=config,
        channel_names=[ch.name for ch in recording.channels]
    )
    
    # Apply pipeline
    processed_data = engine.apply_pipeline()
    
    # Store engine state
    preprocessing_states[recording_id] = engine
    
    return {
        "recording_id": recording_id,
        "status": "preprocessed",
        "n_channels": engine.n_channels,
        "n_samples": engine.n_samples,
        "sampling_rate": engine.sampling_rate,
        "message": "Preprocessing applied successfully",
        "applied_steps": [step.step_type for step in engine.applied_steps],
        "processing_history": engine.processing_history
    }


@router.get("/{recording_id}/preprocess/status")
async def preprocess_status(
    recording_id: int
):
    """Get preprocessing status for a recording."""
    from ...ingestion.router import recordings_db
    
    recording = None
    for sid, rec in recordings_db.items():
        if rec.recording_id == recording_id:
            recording = rec
            break
    
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    
    engine = preprocessing_states.get(recording_id)
    
    if engine is None:
        return {
            "recording_id": recording_id,
            "status": "not_applied",
            "message": "No preprocessing has been applied yet"
        }
    
    return {
        "recording_id": recording_id,
        "status": "completed",
        "n_channels": engine.n_channels,
        "n_samples": engine.n_samples,
        "sampling_rate": engine.sampling_rate,
        "applied_steps": [step.step_type for step in engine.applied_steps],
        "message": "Preprocessing completed successfully"
    }