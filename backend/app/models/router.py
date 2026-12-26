"""Model registry, compatibility reporting, inference and training API."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from ..core.config import MAX_UPLOAD_SIZE
from ..core.http import get_recording_or_404, get_session
from .registry import MODEL_SPECS, registry
from .training import train_from_csv

router = APIRouter(prefix="/models", tags=["models"])


@router.get("/")
async def list_models():
    return {
        "models": registry.describe(),
        "message": "Models marked available=false are specifications only; install a trained and "
                   "evaluated model to enable predictions. No predictions are fabricated.",
    }


@router.get("/{model_id}")
async def get_model(model_id: str):
    if model_id not in MODEL_SPECS:
        raise HTTPException(status_code=404, detail=f"Model '{model_id}' not registered")
    return registry.describe()[model_id]


@router.post("/{model_id}/predict")
async def predict(
    model_id: str,
    recording_id: str = Query(...),
    session=Depends(get_session),
):
    rec = get_recording_or_404(recording_id, session)
    if model_id not in MODEL_SPECS:
        raise HTTPException(status_code=404, detail=f"Model '{model_id}' not registered")
    return registry.predict(rec, model_id)


@router.post("/{model_id}/train")
async def train_model(
    model_id: str,
    dataset: UploadFile = File(...),
    classifier: str = Form(default="logistic_regression"),
    subject_column: str = Form(default="subject"),
    label_column: str = Form(default="label"),
    seed: int = Form(default=42),
):
    """Train a real model from a labeled feature CSV with subject-wise validation."""
    if model_id not in MODEL_SPECS:
        raise HTTPException(status_code=404, detail=f"Model '{model_id}' not registered")
    content = await dataset.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="Dataset too large")
    with tempfile.NamedTemporaryFile("wb", suffix=".csv", delete=False) as tmp:
        tmp.write(content)
        path = Path(tmp.name)
    try:
        result = train_from_csv(path, model_id, classifier=classifier,
                                subject_column=subject_column,
                                label_column=label_column, seed=seed,
                                registry=registry)
        return {"status": "trained_and_installed", **result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        path.unlink(missing_ok=True)


@router.delete("/{model_id}")
async def uninstall_model(model_id: str):
    if model_id not in MODEL_SPECS:
        raise HTTPException(status_code=404, detail=f"Model '{model_id}' not registered")
    removed = registry.remove(model_id)
    return {"model_id": model_id, "removed": removed}
