"""Asynchronous analysis jobs with real stage-based progress and cancellation."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from ..core.http import get_recording_or_404, get_session
from ..core.store import StoredAnalysis, jobs, new_id, progress
from ..core.types import AnalysisRequest
from .engine import _ANALYSES, execute_analysis
from .evidence import build_findings

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post("/")
async def start_analysis(request: Dict[str, Any], session=Depends(get_session)):
    recording_id = str(request.get("recording_id", ""))
    rec = get_recording_or_404(recording_id, session)
    try:
        req = AnalysisRequest(
            analysis_type=request.get("analysis_type", "overview"),
            parameters=request.get("parameters") or {},
            channels=request.get("channels"),
            time_window=request.get("time_window"),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid analysis request: {exc}")
    if req.analysis_type not in ("overview", "all") and req.analysis_type not in _ANALYSES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown analysis type '{req.analysis_type}'. Available: overview, all, "
                   + ", ".join(sorted(_ANALYSES)),
        )
    job = StoredAnalysis(
        analysis_id=new_id(), recording_id=recording_id,
        analysis_type=req.analysis_type, parameters=req.parameters,
    )
    session.analyses[job.analysis_id] = job

    def worker(j: StoredAnalysis) -> Dict[str, Any]:
        return execute_analysis(rec, req, j)

    jobs.submit(job, worker)
    return {
        "analysis_id": job.analysis_id,
        "recording_id": recording_id,
        "analysis_type": req.analysis_type,
        "status": job.status,
        "progress": job.progress,
    }


@router.get("/")
async def list_analyses(
    recording_id: Optional[str] = Query(default=None),
    session=Depends(get_session),
):
    items = [
        {
            "analysis_id": j.analysis_id, "recording_id": j.recording_id,
            "analysis_type": j.analysis_type, "status": j.status,
            "progress": j.progress, "stage": j.stage,
        }
        for j in session.analyses.values()
        if not recording_id or j.recording_id == recording_id
    ]
    return {"analyses": items, "count": len(items)}


def _find_job(analysis_id: str, session) -> StoredAnalysis:
    job = session.analyses.get(analysis_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis not found in this session")
    return job


@router.get("/{analysis_id}/status")
async def analysis_status(analysis_id: str, session=Depends(get_session)):
    j = _find_job(analysis_id, session)
    return {
        "analysis_id": j.analysis_id, "recording_id": j.recording_id,
        "analysis_type": j.analysis_type, "status": j.status,
        "progress": round(j.progress, 4), "stage": j.stage,
        "error": j.error, "duration_sec": getattr(j, "duration_sec", None),
    }


@router.get("/{analysis_id}")
async def get_analysis(analysis_id: str, session=Depends(get_session)):
    j = _find_job(analysis_id, session)
    return {
        "analysis_id": j.analysis_id, "recording_id": j.recording_id,
        "analysis_type": j.analysis_type, "status": j.status,
        "progress": round(j.progress, 4), "stage": j.stage,
        "results": j.results, "error": j.error, "parameters": j.parameters,
    }


@router.get("/{analysis_id}/results")
async def analysis_results(analysis_id: str, session=Depends(get_session)):
    j = _find_job(analysis_id, session)
    if j.status != "completed" or j.results is None:
        raise HTTPException(status_code=409, detail=f"Analysis not completed (status: {j.status})")
    return j.results


@router.post("/{analysis_id}/cancel")
async def cancel_analysis(analysis_id: str, session=Depends(get_session)):
    j = _find_job(analysis_id, session)
    cancelled = jobs.cancel(j)
    if cancelled:
        j.status = "cancelled"
        j.stage = "cancelled"
    return {"analysis_id": analysis_id, "cancelled": cancelled, "status": j.status}


@router.get("/{analysis_id}/export")
async def export_analysis(
    analysis_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    session=Depends(get_session),
):
    j = _find_job(analysis_id, session)
    if j.status != "completed" or j.results is None:
        raise HTTPException(status_code=409, detail="Analysis not completed")
    if format == "json":
        return Response(
            content=json.dumps(j.results, allow_nan=False, default=str, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="ultron_{analysis_id}.json"'},
        )
    # Flatten numeric results into CSV rows
    import io
    import csv
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["section", "key", "value"])
    def _flatten(prefix: str, obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                _flatten(f"{prefix}.{k}" if prefix else str(k), v)
        elif isinstance(obj, list):
            for i, v in enumerate(obj[:500]):
                _flatten(f"{prefix}[{i}]", v)
        elif obj is not None and not isinstance(obj, (bool,)):
            w.writerow([prefix.split(".")[0], prefix, obj])
    _flatten("", j.results)
    return Response(content=out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="ultron_{analysis_id}.csv"'})


@router.get("/findings/{recording_id}")
async def get_findings(recording_id: str, session=Depends(get_session)):
    """Evidence-typed findings grounded exclusively in computed results."""
    from ..models.registry import registry
    rec = get_recording_or_404(recording_id, session)
    results: Dict[str, Any] = dict(rec.results_cache)
    if "quality" not in results and rec.quality:
        results["quality"] = rec.quality.model_dump()
    model_status = registry.compatibility_report(rec)
    return {
        "findings": build_findings(rec.metadata, rec.quality, results, model_status),
        "evidence_legend": {
            "MEASURED": "Directly obtained from the recording header or samples",
            "COMPUTED": "Mathematically derived from the recording",
            "PREDICTED": "Output of a validated statistical or ML model",
            "HYPOTHESIS": "Interpretation requiring additional evidence",
            "UNAVAILABLE": "Cannot be computed due to missing data or incompatible inputs",
        },
    }
