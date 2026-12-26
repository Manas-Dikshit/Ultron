"""Ultron - Brain Signal Intelligence Platform - Analysis Router"""

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any

from ...backend.app.analysis.engine import AnalysisEngine
from ...core.types import RecordingMetadata, AnalysisRequest

router = APIRouter(prefix="/analysis", tags=["analysis"])

# In-memory storage for analysis states
analysis_states: Dict[int, Dict[str, Any]] = {}


@router.post("/{recording_id}")
async def start_analysis(
    recording_id: int,
    request: AnalysisRequest,
    background_tasks: BackgroundTasks
):
    """Start an analysis on a recording.
    
    Requires that the recording has been uploaded and metadata extracted.
    """
    from ...ingestion.router import recordings_db
    
    # Find the recording
    recording = None
    for sid, rec in recordings_db.items():
        if rec.recording_id == recording_id:
            recording = rec
            break
    
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    
    if recording.analysis_status != "uploaded":
        raise HTTPException(
            status_code=400, 
            detail=f"Recording already analyzed (status: {recording.analysis_status})"
        )
    
    # In a full implementation, we'd load the actual signal data
    # For now, create synthetic data based on recording metadata
    n_channels = recording.n_channels or 8
    sampling_rate = recording.sampling_frequency or 256.0
    n_samples = int(sampling_rate * 30)  # 30 seconds of data
    
    # Create random but band-limited signal (simulated EEG)
    np.random.seed(recording_id % 1000)
    time = np.arange(n_samples) / sampling_rate
    
    # Generate multi-channel signal with some frequency content
    signal_data = np.zeros((n_channels, n_samples))
    for ch in range(n_channels):
        # Each channel has some dominant frequency
        dominant_freq = 10.0 + ch * 4.0  # 10, 14, 18, 22 Hz
        phase = np.random.uniform(0, 2 * np.pi)
        amplitude = 50.0 + ch * 5.0
        
        # Add some noise
        noise = np.random.normal(0, 5, n_samples)
        
        # Generate signal at dominant frequency
        signal_data[ch] = amplitude * np.sin(2 * np.pi * dominant_freq * time) + noise
    
    # Create analysis engine
    engine = AnalysisEngine(
        signal_data=signal_data,
        sampling_rate=sampling_rate,
        channel_names=recording.channels or [],
        metadata=recording
    )
    
    # Store analysis state
    analysis_id = recording_id * 100 + 1  # Simple ID generation
    analysis_states[analysis_id] = {
        "recording_id": recording_id,
        "engine": engine,
        "status": "running",
        "progress": 0.0,
        "request": request,
    }
    
    # Mark recording as analyzing
    recording.analysis_status = "analyzing"
    
    # Run analysis in background (simulated - in production would use actual background task)
    # For now, run synchronously for demo
    try:
        # Run frequency analysis
        freq_results = engine.run_frequency_analysis(
            channels=list(range(n_channels)),
            bands={
                "delta": (0.5, 4.0),
                "theta": (4.0, 8.0),
                "alpha": (8.0, 13.0),
                "beta": (13.0, 30.0),
                "gamma": (30.0, 100.0),
            }
        )
        
        # Run statistical features
        stats_results = engine.run_statistical_features(channels=list(range(n_channels)))
        
        # Run connectivity analysis
        connectivity_results = engine.run_connectivity_analysis(method="pearson")
        
        # Update state
        analysis_states[analysis_id].update({
            "status": "completed",
            "progress": 1.0,
            "results": {
                "frequency_analysis": freq_results,
                "statistical_features": stats_results,
                "connectivity": connectivity_results,
            }
        })
        
        # Mark recording as completed
        recording.analysis_status = "completed"
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        analysis_states[analysis_id].update({
            "status": "failed",
            "error": str(e),
            "progress": 0.0,
        })
        recording.analysis_status = "failed"
    
    return {
        "analysis_id": analysis_id,
        "recording_id": recording_id,
        "status": analysis_states[analysis_id]["status"],
        "message": "Analysis started successfully",
        "progress": 0.0,
    }


@router.get("/{analysis_id}/status")
async def analysis_status(analysis_id: int):
    """Get analysis status and results."""
    state = analysis_states.get(analysis_id)
    
    if state is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    return {
        "analysis_id": analysis_id,
        "recording_id": state["recording_id"],
        "status": state["status"],
        "progress": state.get("progress", 0.0),
        "results": state.get("results"),
        "error": state.get("error"),
    }


@router.get("/{analysis_id}/results")
async def analysis_results(analysis_id: int):
    """Get analysis results."""
    state = analysis_states.get(analysis_id)
    
    if state is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    if state["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Analysis not completed yet (status: {state['status']})"
        )
    
    return state.get("results", {})