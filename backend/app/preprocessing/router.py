"""Preprocessing API operating on the actual raw recording with full history."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query

from ..core.config import ULTRON_VERSION
from ..core.http import get_recording_or_404, get_session
from ..core.store import Recording
from ..core.types import PreprocessingConfig, ProcessingStep
from .engine import PreprocessingEngine

router = APIRouter(prefix="/recordings", tags=["preprocessing"])


def _channel_summary(data: np.ndarray, sf: float) -> Dict[str, Any]:
    from scipy import signal as scipy_signal
    from ..analysis.spectral import FrequencyAnalysis
    fa = FrequencyAnalysis(np.asarray(data, dtype=np.float64), sf)
    out = {}
    for i in range(data.shape[0]):
        f, psd = fa.channel_psd(i, max_bins=400)
        out[f"Ch{i+1}"] = {
            "rms_uv": round(float(np.sqrt(np.mean(data[i] ** 2))), 4),
            "mean_uv": round(float(np.mean(data[i])), 4),
            "peak_to_peak_uv": round(float(np.ptp(data[i])), 4),
            "alpha_power_uv2": round(fa.compute_band_power(f, psd, (8, 13)), 4),
        }
    return out


def _apply(rec: Recording, config: PreprocessingConfig) -> Dict[str, Any]:
    raw = np.asarray(rec.raw_data(), dtype=np.float64)
    engine = PreprocessingEngine(
        signal_data=raw,
        sampling_rate=rec.raw_sampling_rate,
        config=config,
        channel_names=rec.raw_channel_names,
    )
    try:
        processed = engine.apply_pipeline()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if processed.shape[1] < 2 or not np.all(np.isfinite(processed)):
        raise HTTPException(status_code=400, detail="Preprocessing produced invalid or non-finite samples")

    rec.set_processed(processed)
    rec.processing_history = engine.processing_history
    rec.results_cache = {}
    # Update active metadata to reflect processed signal, preserving raw metadata separately
    rec.metadata.sampling_frequency = engine.sampling_rate
    rec.metadata.n_channels = engine.n_channels
    rec.metadata.n_samples = engine.n_samples
    rec.metadata.recording_duration = engine.n_samples / engine.sampling_rate
    rec.metadata.channels = [
        (rec.metadata.channels[rec.raw_channel_names.index(name)].model_copy(update={"is_good": name not in engine.excluded_channels})
         if name in rec.raw_channel_names else rec.metadata.channels[0].model_copy(update={"name": name}))
        for name in engine.channel_names
    ]
    return {
        "recording_id": rec.metadata.recording_id,
        "status": "preprocessed",
        "n_channels": engine.n_channels,
        "n_samples": engine.n_samples,
        "sampling_rate": engine.sampling_rate,
        "recording_duration": rec.metadata.recording_duration,
        "applied_steps": [s.step_type for s in engine.applied_steps if s.applied],
        "excluded_channels": engine.excluded_channels,
        "rejected_segments": engine.rejected_segments,
        "processing_history": engine.processing_history,
        "software_versions": engine.processing_history[0]["software"] if engine.processing_history else {"ultron": ULTRON_VERSION},
        "before_summary": _channel_summary(raw[:, :min(raw.shape[1], 10000)], rec.raw_sampling_rate),
        "after_summary": _channel_summary(processed[:, :min(processed.shape[1], 10000)], engine.sampling_rate),
    }


@router.post("/{recording_id}/preprocess")
async def preprocess_recording(
    recording_id: str,
    config: Dict[str, Any],
    session=Depends(get_session),
):
    """Apply an ordered preprocessing pipeline to the raw signal (never destructive)."""
    rec = get_recording_or_404(recording_id, session)
    try:
        parsed = PreprocessingConfig(**config)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid preprocessing config: {exc}")
    if not parsed.steps:
        return {"recording_id": recording_id, "status": "unchanged", "message": "No steps provided"}
    return _apply(rec, parsed)


@router.get("/{recording_id}/preprocess")
async def preprocess_status(recording_id: str, session=Depends(get_session)):
    rec = get_recording_or_404(recording_id, session)
    return {
        "recording_id": recording_id,
        "preprocessed": rec.metadata.preprocessed,
        "processing_history": rec.processing_history,
        "current_sampling_rate": rec.active_sampling_rate(),
        "current_channels": rec.active_channel_names(),
        "raw_sampling_rate": rec.raw_sampling_rate,
        "raw_channels": rec.raw_channel_names,
    }


@router.post("/{recording_id}/preprocess/reset")
async def reset_preprocessing(recording_id: str, session=Depends(get_session)):
    """Restore the original raw recording."""
    rec = get_recording_or_404(recording_id, session)
    rec.reset_processed()
    rec.metadata.sampling_frequency = rec.raw_sampling_rate
    rec.metadata.n_channels = len(rec.raw_channel_names)
    rec.metadata.n_samples = rec.raw_data().shape[1]
    rec.metadata.recording_duration = rec.metadata.n_samples / rec.raw_sampling_rate
    rec.metadata.channels = [
        c.model_copy(update={"name": n, "is_good": True})
        for c, n in zip(rec.metadata.channels, rec.raw_channel_names)
    ] if len(rec.metadata.channels) == len(rec.raw_channel_names) else rec.metadata.channels
    return {"recording_id": recording_id, "status": "reset", "preprocessed": False}


@router.post("/{recording_id}/preprocess/ica")
async def compute_ica(
    recording_id: str,
    n_components: Optional[int] = Query(default=None, ge=2, le=40),
    session=Depends(get_session),
):
    """Compute ICA components for user inspection and explicit exclusion."""
    rec = get_recording_or_404(recording_id, session)
    data = rec.processed_data()
    names = rec.active_channel_names()
    engine = PreprocessingEngine(np.asarray(data, dtype=np.float64), rec.active_sampling_rate(),
                                 channel_names=names)
    try:
        return engine.compute_ica(n_components=n_components)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
