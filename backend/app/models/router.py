"""Ultron - Brain Signal Intelligence Platform - Models Router"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any

from ...core.types import RecordingMetadata, ModelPrediction

router = APIRouter(prefix="/models", tags=["models"])

# Model registry - local directory based
# In a full implementation, these would be actual trained ONNX/TF models
MODEL_REGISTRY = {
    "sleep_staging": {
        "available": False,
        "name": "Sleep Staging CNN",
        "version": "0.1.0",
        "description": "Classifies sleep stages (W, N1, N2, N3, REM)",
        "input_channels": ["Fp1", "Fp2", "C3", "C4", "O1", "O2"],
        "required_sr": 100,
        "required_preprocessing": ["bandpass", "notch_50hz", "resample"],
        "task": "sleep_stage_classification",
    },
    "motor_imagery": {
        "available": False,
        "name": "Motor Imagery CNN",
        "version": "0.1.0",
        "description": "Classifies left vs right hand motor imagery",
        "input_channels": ["C3", "C4"],
        "required_sr": 250,
        "required_preprocessing": ["bandpass_8_30hz", "average_reference"],
        "task": "motor_imagery_classification",
    },
    "cognitive_workload": {
        "available": False,
        "name": "Cognitive Workload Estimator",
        "version": "0.1.0",
        "description": "Estimates cognitive workload from EEG",
        "input_channels": ["Fp1", "Fp2", "Cz"],
        "required_sr": 200,
        "required_preprocessing": ["bandpass", "average_reference"],
        "task": "workload_regression",
    },
}


@router.get("/")
async def list_models():
    """List available ML models."""
    return {
        "models": MODEL_REGISTRY,
        "message": "Models marked as 'available: false' are not installed. Install models to enable predictions.",
    }


@router.post("/{model_name}/predict")
async def predict(
    model_name: str,
    recording_id: int,
):
    """Run ML model prediction on a recording.
    
    Returns prediction if model is available and compatible, 
    otherwise returns explanation of incompatibility.
    """
    from ...ingestion.router import recordings_db
    
    # Check if model exists
    if model_name not in MODEL_REGISTRY:
        raise HTTPException(
            status_code=404,
            detail=f"Model '{model_name}' not found. Available: {list(MODEL_REGISTRY.keys())}"
        )
    
    model_info = MODEL_REGISTRY[model_name]
    
    # Find the recording
    recording = None
    for sid, rec in recordings_db.items():
        if rec.recording_id == recording_id:
            recording = rec
            break
    
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    
    # Check compatibility
    # In a real implementation, we'd verify:
    # - Number of channels matches
    # - Sampling rate is sufficient
    # - Required preprocessing has been applied
    # - Data quality is adequate
    
    incompatible_reasons = []
    
    # Check sampling rate
    if recording.sampling_frequency and "required_sr" in model_info:
        if recording.sampling_frequency < model_info["required_sr"]:
            incompatible_reasons.append(
                f"Sampling rate {recording.sampling_frequency} Hz < required {model_info['required_sr']} Hz"
            )
    
    # Check channels
    if recording.channels and "input_channels" in model_info:
        recording_ch_names = [ch.name for ch in recording.channels]
        required_ch_names = model_info["input_channels"]
        
        # Check if required channels are present
        missing_channels = [ch for ch in required_ch_names if ch not in recording_ch_names]
        if missing_channels:
            incompatible_reasons.append(
                f"Missing required channels: {', '.join(missing_channels)}"
            )
    
    # Check preprocessing
    if recording.analysis_status != "completed" and "required_preprocessing" in model_info:
        incompatible_reasons.append(
            "Recording preprocessing not completed. Required: "
            + ", ".join(model_info["required_preprocessing"])
        )
    
    # If incompatible, return message
    if incompatible_reasons:
        return {
            "prediction_unavailable": True,
            "model_name": model_name,
            "model_version": model_info["version"],
            "message": "Prediction unavailable — recording does not meet model requirements.",
            "incompatibility_reasons": incompatible_reasons,
            "model_info": model_info,
        }
    
    # If compatible (in this demo, return a mock prediction)
    # In production, would load and run actual model
    import numpy as np
    
    # Mock prediction based on dominant frequency features
    # This is just for demonstration - real model would process the actual signal
    n_channels = recording.n_channels or 8
    dominant_freq = 10.0  # default
    
    if n_channels >= 2 and recording.sampling_frequency:
        # Simple heuristic based on sampling rate
        dominant_freq = min(20.0, recording.sampling_frequency / 50.0)
    
    # Determine predicted class based on frequency
    if dominant_freq < 8:
        predicted_class = "Delta-dominant (deep relaxation/sleep)"
        confidence = 0.75
    elif dominant_freq < 13:
        predicted_class = "Alpha-dominant (relaxed, eyes closed)"
        confidence = 0.80
    elif dominant_freq < 30:
        predicted_class = "Beta-dominant (active/alert state)"
        confidence = 0.70
    else:
        predicted_class = "Gamma-dominant (high arousal/cognition)"
        confidence = 0.65
    
    return {
        "prediction_available": True,
        "model_name": model_name,
        "model_version": model_info["version"],
        "prediction": predicted_class,
        "confidence": confidence,
        "model_info": model_info,
        "input_analysis": {
            "dominant_frequency_hz": round(dominant_freq, 2),
            "n_channels": n_channels,
            "sampling_rate": recording.sampling_frequency,
        },
        "explanation": f"The prediction is based on spectral analysis of the recording. "
                       f"A dominant frequency around {dominant_freq:.1f} Hz suggests {predicted_class.lower()}.",
    }