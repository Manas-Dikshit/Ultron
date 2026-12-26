"""Recording ingestion, validation, metadata and windowed signal endpoints."""

from __future__ import annotations

import io
import json
import os
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import Response

from ..core.config import ALLOWED_EXTENSIONS, MAX_UPLOAD_SIZE
from ..core.http import get_recording_or_404, get_session
from ..core.store import Recording, make_recording, serialize_metadata, sessions
from .readers import (
    CsvConfig, IngestionError, extract_zip, inspect_csv, read_recording_file,
)

router = APIRouter(prefix="/recordings", tags=["recordings"])


def _parse_csv_config(raw: Optional[str]) -> Optional[CsvConfig]:
    if not raw:
        return None
    try:
        d = json.loads(raw) if isinstance(raw, str) else raw
        return CsvConfig(**d)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV configuration: {exc}")


def _save_upload(content: bytes, filename: str, directory: Path) -> Path:
    name = Path(filename).name
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    path = directory / name
    path.write_bytes(content)
    return path


@router.post("/")
async def upload_recording(
    files: List[UploadFile] = File(...),
    csv_config: Optional[str] = Form(default=None),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
    session_id: Optional[str] = Query(default=None),
):
    """Upload one or more EEG files (companion files, ZIP bundles, or single recordings)."""
    session = get_session(x_session_id, session_id)
    cfg = _parse_csv_config(csv_config)
    staged: List[Path] = []
    total_size = 0
    try:
        for f in files:
            content = await f.read()
            total_size += len(content)
            if total_size > MAX_UPLOAD_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail=f"Upload exceeds {MAX_UPLOAD_SIZE // (1024*1024)} MB limit",
                )
            staged.append(_save_upload(content, f.filename or "upload", session.directory))

        # Expand ZIP archives
        expanded: List[Path] = []
        for p in staged:
            if p.suffix.lower() == ".zip":
                try:
                    expanded.extend(extract_zip(p, session.directory / "zip_extract"))
                except IngestionError as exc:
                    raise HTTPException(status_code=400, detail=str(exc))
            else:
                expanded.append(p)
        staged = expanded
        if not staged:
            raise HTTPException(status_code=400, detail="No supported EEG files found in upload")

        # Pick primary file: prefer .vhdr/.set/.fif/.edf/.bdf/.gdf/.csv over companion files
        priority = {".vhdr": 0, ".set": 0, ".fif": 0, ".edf": 1, ".edf+": 1,
                    ".bdf": 1, ".gdf": 1, ".csv": 1, ".mat": 1}
        staged.sort(key=lambda p: priority.get(p.suffix.lower(), 9))
        main = staged[0]
        companions = [str(p) for p in staged[1:]]

        try:
            parsed = read_recording_file(main, csv_config=cfg, companion_paths=companions)
        except IngestionError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to parse recording: {exc}")
        finally:
            # Remove staged raw upload files; numerical .npy is the sole persisted form
            for p in expanded:
                try:
                    p.unlink()
                except OSError:
                    pass

        rec = make_recording(
            session=session,
            data=parsed.data,
            sampling_rate=parsed.sampling_rate,
            channel_names=parsed.channel_names,
            file_origin=Path(main.name).name,
            file_format=parsed.file_format,
            channel_types=parsed.channel_types,
            channel_units=parsed.channel_units,
            positions=parsed.positions,
            position_source=parsed.position_source,
            events=parsed.events,
            metadata_extra=parsed.metadata,
            warnings_list=parsed.warnings,
        )
        # Lightweight initial assessment on actual data
        from ..analysis.engine import compute_overview
        overview = compute_overview(rec)
        rec.results_cache["overview"] = overview
        return {
            "session_id": session.session_id,
            "recording": serialize_metadata(rec),
            "message": "Recording uploaded, validated and assessed successfully",
        }
    except HTTPException:
        raise
    except Exception as exc:
        for p in staged:
            try:
                p.unlink()
            except OSError:
                pass
        raise HTTPException(status_code=500, detail=f"Upload failed: {exc}")


@router.post("/inspect-csv")
async def inspect_csv_file(
    file: UploadFile = File(...),
    delimiter: str = Form(default=","),
    has_header: bool = Form(default=True),
):
    """Inspect CSV columns and preview rows before configuring import."""
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="File too large")
    try:
        text = content.decode("utf-8-sig", errors="replace")
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".csv", encoding="utf-8", delete=False) as tmp:
            tmp.write(text)
            tmp_path = tmp.name
        try:
            return inspect_csv(tmp_path, delimiter=delimiter, has_header=has_header)
        finally:
            os.unlink(tmp_path)
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/")
async def list_recordings(session: Any = None,
                          x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
                          session_id: Optional[str] = Query(default=None)):
    session = get_session(x_session_id, session_id, create=False)
    # If no session header, return nothing rather than creating an empty session
    return {
        "session_id": session.session_id if session else None,
        "recordings": [serialize_metadata(r) for r in session.recordings.values()] if session else [],
        "count": len(session.recordings) if session else 0,
    }


@router.delete("/")
async def clear_recordings(x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
                           session_id: Optional[str] = Query(default=None)):
    """Delete all recordings and analyses in the current session."""
    sid = session_id or x_session_id
    if not sid:
        raise HTTPException(status_code=400, detail="session_id or X-Session-Id header required")
    removed = sessions.clear_session(sid)
    return {"status": "cleared" if removed else "not_found", "session_id": sid}


@router.get("/{recording_id}")
async def get_recording(recording_id: str,
                        x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
                        session_id: Optional[str] = Query(default=None)):
    session = get_session(x_session_id, session_id, create=False)
    rec = get_recording_or_404(recording_id, session)
    return serialize_metadata(rec)


@router.delete("/{recording_id}")
async def delete_recording(recording_id: str,
                           x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
                           session_id: Optional[str] = Query(default=None)):
    sid = session_id or x_session_id
    session = get_session(x_session_id, session_id, create=False)
    get_recording_or_404(recording_id, session)
    sessions.delete_recording(sid, recording_id)
    return {"status": "deleted", "recording_id": recording_id}


@router.get("/{recording_id}/metadata")
async def get_metadata(recording_id: str, session=__import__("fastapi").Depends(get_session)):
    rec = get_recording_or_404(recording_id, session)
    return serialize_metadata(rec)


@router.get("/{recording_id}/channels")
async def get_channels(recording_id: str, session=__import__("fastapi").Depends(get_session)):
    rec = get_recording_or_404(recording_id, session)
    return {"channels": [c.model_dump() for c in rec.metadata.channels],
            "position_source": rec.metadata.channels[0].position_source if rec.metadata.channels else "none"}


@router.get("/{recording_id}/quality")
async def get_quality(recording_id: str, session=__import__("fastapi").Depends(get_session)):
    rec = get_recording_or_404(recording_id, session)
    if rec.quality is None:
        from ..analysis.engine import compute_quality
        return compute_quality(rec)
    return rec.quality.model_dump()


@router.get("/{recording_id}/events")
async def get_events(recording_id: str, session=__import__("fastapi").Depends(get_session)):
    from ..analysis.events import events_timeline
    rec = get_recording_or_404(recording_id, session)
    return events_timeline(rec.metadata.events, rec.metadata.recording_duration)


@router.post("/{recording_id}/events/import")
async def import_events(
    recording_id: str,
    file: UploadFile = File(...),
    onset_column: str = Form(default="onset"),
    description_column: str = Form(default="description"),
    duration_column: Optional[str] = Form(default=None),
    session=__import__("fastapi").Depends(get_session),
):
    """Import event markers from CSV (onset in seconds, description, optional duration)."""
    import csv
    rec = get_recording_or_404(recording_id, session)
    content = (await file.read()).decode("utf-8-sig", errors="replace")
    rows = list(csv.DictReader(io.StringIO(content)))
    if not rows:
        raise HTTPException(status_code=400, detail="Event CSV has no data rows")
    events = []
    sf = rec.active_sampling_rate()
    for r in rows:
        try:
            onset = float(r[onset_column])
            desc = str(r.get(description_column, "") or "event")
            dur = float(r[duration_column]) if duration_column and r.get(duration_column) else 0.0
            events.append({
                "onset": onset, "duration": dur, "description": desc,
                "sample": int(round(onset * sf)),
            })
        except (KeyError, ValueError, TypeError):
            continue
    if not events:
        raise HTTPException(status_code=400, detail="No valid event rows found; check column names")
    rec.metadata.events = events
    rec.metadata.event_count = len(events)
    rec.results_cache.pop("erp", None)
    return {"status": "imported", "count": len(events), "label_counts": {
        lbl: sum(1 for e in events if e["description"] == lbl)
        for lbl in sorted({e["description"] for e in events})
    }}


@router.get("/{recording_id}/signal")
async def get_signal(
    recording_id: str,
    start: float = Query(default=0.0, ge=0),
    duration: Optional[float] = Query(default=None, gt=0),
    channels: Optional[str] = Query(default=None, description="comma-separated channel names"),
    max_points: int = Query(default=1200, ge=100, le=4000),
    processed: bool = Query(default=False),
    session=__import__("fastapi").Depends(get_session),
):
    """Windowed, peak-preserving signal retrieval. Never sends entire long recordings."""
    rec = get_recording_or_404(recording_id, session)
    data = rec.processed_data() if processed else rec.raw_data()
    sf = rec.active_sampling_rate() if processed else rec.raw_sampling_rate
    names = rec.active_channel_names() if processed else rec.raw_channel_names
    n_samp = data.shape[1]
    s0 = max(0, min(n_samp - 1, int(round(start * sf))))
    if duration is not None:
        s1 = min(n_samp, max(s0 + 1, int(round((start + duration) * sf))))
    else:
        s1 = n_samp
    sel_names = [c.strip() for c in channels.split(",") if c.strip()] if channels else names
    idx = [names.index(c) for c in sel_names if c in names]
    if not idx:
        raise HTTPException(status_code=400, detail="No valid channels selected")

    n = s1 - s0
    step = max(1, int(np.ceil(n / max_points)))
    series: Dict[str, Any] = {}
    for i in idx:
        seg = np.asarray(data[i, s0:s1], dtype=np.float64)
        n_buckets = int(np.ceil(len(seg) / step))
        bucket_times = (s0 + np.arange(n_buckets) * step + step / 2.0) / sf
        mins, maxs, representative = [], [], []
        for b in range(n_buckets):
            chunk = seg[b * step:(b + 1) * step]
            if len(chunk) == 0:
                continue
            lo, hi = float(np.min(chunk)), float(np.max(chunk))
            # Preserve peak: choose sample with max deviation from bucket mean
            k = int(np.argmax(np.abs(chunk - np.mean(chunk))))
            mins.append(lo); maxs.append(hi); representative.append(float(chunk[k]))
        series[names[i]] = {
            "times": [round(float(t), 5) for t in bucket_times[:len(mins)]],
            "values": [round(float(v), 4) for v in representative],
            "min": [round(float(v), 4) for v in mins],
            "max": [round(float(v), 4) for v in maxs],
        }
    return {
        "recording_id": recording_id,
        "sampling_rate": sf,
        "start_sec": round(s0 / sf, 5),
        "end_sec": round(s1 / sf, 5),
        "total_duration_sec": round(n_samp / sf, 5),
        "n_samples_returned_range": n,
        "downsampling_step": step,
        "processed": processed,
        "units": "µV",
        "series": series,
        "note": "Peak-preserving display downsampling; scientific computations use full-resolution samples.",
    }


@router.get("/{recording_id}/export/signal")
async def export_signal(
    recording_id: str,
    start: float = Query(default=0.0, ge=0),
    duration: Optional[float] = Query(default=None, gt=0),
    channels: Optional[str] = Query(default=None),
    processed: bool = Query(default=True),
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    session=__import__("fastapi").Depends(get_session),
):
    """Export actual signal samples (windowed) as CSV or JSON."""
    import csv as _csv
    rec = get_recording_or_404(recording_id, session)
    data = rec.processed_data() if processed else rec.raw_data()
    sf = rec.active_sampling_rate() if processed else rec.raw_sampling_rate
    names = rec.active_channel_names() if processed else rec.raw_channel_names
    s0 = max(0, min(data.shape[1] - 1, int(round(start * sf))))
    s1 = data.shape[1] if duration is None else min(data.shape[1], s0 + int(round(duration * sf)))
    idx = [names.index(c) for c in channels.split(",") if c in names] if channels else list(range(len(names)))
    if not idx:
        raise HTTPException(status_code=400, detail="No valid channels")
    sel_names = [names[i] for i in idx]
    if format == "json":
        return {
            "recording_id": recording_id, "sampling_rate": sf, "units": "µV",
            "channels": sel_names, "start_sample": s0, "end_sample": s1,
            "data": {n: [round(float(v), 5) for v in data[i, s0:s1]] for i, n in zip(idx, sel_names)},
        }
    out = io.StringIO()
    w = _csv.writer(out)
    w.writerow(["time_s"] + sel_names)
    times = np.arange(s0, s1) / sf
    arr = np.asarray(data[idx, s0:s1], dtype=np.float64).T
    for t, row in zip(times, arr):
        w.writerow([f"{t:.6f}"] + [f"{v:.5f}" for v in row])
    return Response(content=out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="ultron_{recording_id}_signal.csv"'})
