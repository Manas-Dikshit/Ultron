"""In-memory session state, temporary numerical storage, and local job manager.

No database is used. Raw recordings are written as float32 .npy memory-mapped files
inside a per-session temporary directory and deleted on expiry or explicit removal.
"""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from .config import (
    ANALYSIS_TIMEOUT_SEC, MAX_CONCURRENT_JOBS, SESSION_TIMEOUT_MINUTES,
    TEMP_DIR, CLEANUP_INTERVAL_SEC,
)
from .types import EventMarker, QualityAssessment, RecordingMetadata


def new_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class StoredAnalysis:
    analysis_id: str
    recording_id: str
    analysis_type: str
    status: str = "queued"        # queued, running, completed, failed, cancelled
    progress: float = 0.0
    stage: str = "queued"
    results: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    cancel_requested: bool = False


@dataclass
class Recording:
    metadata: RecordingMetadata
    session_id: str
    raw_path: Path
    processed_path: Optional[Path] = None
    _raw_cache: Optional[np.ndarray] = None
    _processed_cache: Optional[np.ndarray] = None
    quality: Optional[QualityAssessment] = None
    processing_history: List[Dict[str, Any]] = field(default_factory=list)
    results_cache: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # Original sampling rate / channel names always preserved from raw recording
    raw_sampling_rate: float = 0.0
    raw_channel_names: List[str] = field(default_factory=list)
    insights: List[Dict[str, Any]] = field(default_factory=list)

    def raw_data(self) -> np.ndarray:
        """Return read-only memory-mapped raw data (n_channels, n_samples), float64 view."""
        if self._raw_cache is None:
            self._raw_cache = np.load(self.raw_path, mmap_mode="r")
        return self._raw_cache

    def processed_data(self) -> np.ndarray:
        """Return the processed signal (or raw when no preprocessing applied)."""
        if self._processed_cache is not None:
            return self._processed_cache
        if self.processed_path and self.processed_path.exists():
            self._processed_cache = np.load(self.processed_path, mmap_mode="r")
            return self._processed_cache
        return self.raw_data()

    def _unlink_processed(self) -> None:
        """Close the memory map before deleting its file (required on Windows)."""
        self._processed_cache = None
        path = self.processed_path
        self.processed_path = None
        if path and path.exists():
            try:
                path.unlink()
            except PermissionError:
                import gc
                gc.collect()
                try:
                    path.unlink()
                except OSError:
                    pass

    def set_processed(self, data: np.ndarray) -> None:
        """Persist processed data in the session temp directory."""
        path = self.raw_path.parent / f"{self.metadata.recording_id}_processed.npy"
        self._unlink_processed()
        np.save(path, np.asarray(data, dtype=np.float32))
        self.processed_path = path
        self._processed_cache = np.load(path, mmap_mode="r")
        self.metadata.preprocessed = True

    def reset_processed(self) -> None:
        self._unlink_processed()
        self.processing_history = []
        self.results_cache = {}
        self.metadata.preprocessed = False

    def active_channel_names(self) -> List[str]:
        return [c.name for c in self.metadata.channels]

    def active_sampling_rate(self) -> float:
        return self.metadata.sampling_frequency

    def cleanup(self) -> None:
        self._raw_cache = None
        self._processed_cache = None
        for p in (self.raw_path, self.processed_path):
            if p and p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass


@dataclass
class Session:
    session_id: str
    directory: Path
    created_at: float = field(default_factory=time.time)
    last_access: float = field(default_factory=time.time)
    recordings: Dict[str, Recording] = field(default_factory=dict)
    analyses: Dict[str, StoredAnalysis] = field(default_factory=dict)
    reports: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    lock: threading.RLock = field(default_factory=threading.RLock)

    def touch(self) -> None:
        self.last_access = time.time()

    def is_expired(self, now: Optional[float] = None) -> bool:
        now = now or time.time()
        return (now - self.last_access) > SESSION_TIMEOUT_MINUTES * 60

    def destroy(self) -> None:
        with self.lock:
            for rec in self.recordings.values():
                rec.cleanup()
            self.recordings.clear()
            self.analyses.clear()
            self.reports.clear()
            if self.directory.exists():
                shutil.rmtree(self.directory, ignore_errors=True)


class SessionManager:
    """Thread-safe session registry with automatic expiration cleanup."""

    def __init__(self) -> None:
        self._sessions: Dict[str, Session] = {}
        self._lock = threading.RLock()
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        self._stop = threading.Event()
        self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self._cleanup_thread.start()

    def get(self, session_id: Optional[str], create: bool = True) -> Optional[Session]:
        if session_id:
            with self._lock:
                session = self._sessions.get(session_id)
                if session is not None:
                    if session.is_expired():
                        self._destroy(session_id)
                    else:
                        session.touch()
                        return session
                if not create:
                    return None
        sid = session_id or new_id()
        # Ensure uniqueness if caller supplied an existing id that expired
        with self._lock:
            if sid in self._sessions:
                sid = new_id()
            directory = TEMP_DIR / f"session_{sid}"
            directory.mkdir(parents=True, exist_ok=True)
            session = Session(session_id=sid, directory=directory)
            self._sessions[sid] = session
            return session

    def find_recording(self, recording_id: str) -> Optional[Recording]:
        with self._lock:
            for session in self._sessions.values():
                rec = session.recordings.get(recording_id)
                if rec is not None:
                    session.touch()
                    return rec
        return None

    def find_analysis(self, analysis_id: str) -> Optional[tuple[Session, StoredAnalysis]]:
        with self._lock:
            for session in self._sessions.values():
                job = session.analyses.get(analysis_id)
                if job is not None:
                    session.touch()
                    return session, job
        return None

    def delete_recording(self, session_id: Optional[str], recording_id: str) -> bool:
        session = self.get(session_id, create=False)
        if session is None:
            return False
        with session.lock:
            rec = session.recordings.pop(recording_id, None)
            if rec is None:
                return False
            # Cancel any running analyses for this recording
            for job in session.analyses.values():
                if job.recording_id == recording_id and job.status in ("queued", "running"):
                    job.cancel_requested = True
            rec.cleanup()
        return True

    def clear_session(self, session_id: str) -> bool:
        with self._lock:
            return self._destroy(session_id)

    def _destroy(self, session_id: str) -> bool:
        session = self._sessions.pop(session_id, None)
        if session is None:
            return False
        session.destroy()
        return True

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            return {
                "active_sessions": len(self._sessions),
                "recordings": sum(len(s.recordings) for s in self._sessions.values()),
                "analyses": sum(len(s.analyses) for s in self._sessions.values()),
                "oldest_session_age_sec": round(
                    max([now - s.created_at for s in self._sessions.values()], default=0.0), 1
                ),
            }

    def _cleanup_loop(self) -> None:
        while not self._stop.wait(CLEANUP_INTERVAL_SEC):
            try:
                now = time.time()
                expired = [
                    sid for sid, s in self._sessions.items() if s.is_expired(now)
                ]
                for sid in expired:
                    with self._lock:
                        self._destroy(sid)
            except Exception:
                pass

    def shutdown(self) -> None:
        self._stop.set()
        with self._lock:
            for sid in list(self._sessions.keys()):
                self._destroy(sid)


class CancelledError(Exception):
    pass


class JobManager:
    """Cooperative local job executor with real stage-based progress."""

    def __init__(self, max_workers: int = MAX_CONCURRENT_JOBS) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ultron-job")
        self._futures: Dict[str, Any] = {}

    def submit(
        self,
        job: StoredAnalysis,
        fn: Callable[[StoredAnalysis], Dict[str, Any]],
        timeout: float = ANALYSIS_TIMEOUT_SEC,
    ) -> None:
        def runner() -> None:
            if job.cancel_requested:
                job.status = "cancelled"
                return
            job.status = "running"
            job.stage = "starting"
            job.progress = 0.0
            started = time.time()
            try:
                result = fn(job)
                if job.cancel_requested:
                    job.status = "cancelled"
                    return
                if not isinstance(result, dict):
                    raise RuntimeError("Analysis returned an invalid result structure")
                job.results = result
                job.progress = 1.0
                job.stage = "completed"
                job.status = "completed"
            except CancelledError:
                job.status = "cancelled"
                job.stage = "cancelled"
            except Exception as exc:
                job.status = "failed"
                job.error = f"{type(exc).__name__}: {exc}"
                job.stage = "failed"
                traceback.print_exc()
            finally:
                job.duration_sec = round(time.time() - started, 3)

        future = self._executor.submit(runner)
        self._futures[job.analysis_id] = future

    def cancel(self, job: StoredAnalysis) -> bool:
        if job.status not in ("queued", "running"):
            return False
        job.cancel_requested = True
        future = self._futures.get(job.analysis_id)
        if future is not None:
            future.cancel()
        return True

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


sessions = SessionManager()
jobs = JobManager()


def check_cancel(job: StoredAnalysis) -> None:
    if job.cancel_requested:
        raise CancelledError("Analysis cancelled")


def progress(job: StoredAnalysis, value: float, stage: str) -> None:
    job.progress = max(0.0, min(1.0, float(value)))
    job.stage = stage
    check_cancel(job)


def make_recording(
    session: Session,
    data: np.ndarray,
    sampling_rate: float,
    channel_names: List[str],
    file_origin: str,
    file_format: str,
    channel_types: Optional[List[str]] = None,
    channel_units: Optional[List[str]] = None,
    positions: Optional[Dict[str, List[float]]] = None,
    position_source: str = "none",
    events: Optional[List[EventMarker]] = None,
    metadata_extra: Optional[Dict[str, Any]] = None,
    warnings_list: Optional[List[str]] = None,
) -> Recording:
    """Persist an ingested recording and construct its in-memory state."""
    arr = np.ascontiguousarray(data, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[0] < 1 or arr.shape[1] < 1:
        raise ValueError("Signal data must be a non-empty 2D array (channels x samples)")
    rec_id = new_id()
    raw_path = session.directory / f"{rec_id}_raw.npy"
    np.save(raw_path, arr)

    meta = metadata_extra or {}
    channels = []
    for i, name in enumerate(channel_names):
        pos = (positions or {}).get(name)
        channels.append({
            "name": name,
            "channel_type": channel_types[i] if channel_types and i < len(channel_types) else "EEG",
            "units": "µV",
            "original_units": channel_units[i] if channel_units and i < len(channel_units) else "µV",
            "physical_min": float(np.nanmin(arr[i])) if np.isfinite(arr[i]).any() else None,
            "physical_max": float(np.nanmax(arr[i])) if np.isfinite(arr[i]).any() else None,
            "position": pos,
            "position_source": position_source if pos else "none",
            "is_good": True,
        })

    events = events or []
    metadata = RecordingMetadata(
        recording_id=rec_id,
        file_origin=file_origin,
        file_format=file_format,
        session_id=session.session_id,
        sampling_frequency=float(sampling_rate),
        recording_duration=float(arr.shape[1] / sampling_rate),
        n_channels=arr.shape[0],
        n_samples=arr.shape[1],
        channels=channels,
        events=events,
        event_count=len(events),
        units="µV",
        warnings=warnings_list or [],
        **{k: v for k, v in meta.items() if k in RecordingMetadata.model_fields},
    )
    rec = Recording(
        metadata=metadata,
        session_id=session.session_id,
        raw_path=raw_path,
        raw_sampling_rate=float(sampling_rate),
        raw_channel_names=list(channel_names),
    )
    with session.lock:
        session.recordings[rec_id] = rec
    return rec


def serialize_metadata(rec: Recording) -> Dict[str, Any]:
    d = rec.metadata.model_dump()
    d["created_at"] = datetime.fromtimestamp(rec.raw_path.stat().st_mtime, tz=timezone.utc).isoformat() \
        if rec.raw_path.exists() else None
    return d
