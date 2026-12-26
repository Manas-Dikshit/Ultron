"""Shared HTTP helpers for session resolution and error formatting."""

from __future__ import annotations

from fastapi import Header, HTTPException, Query
from typing import Optional

from .store import Session, sessions


def get_session(
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
    session_id: Optional[str] = Query(default=None),
    create: bool = True,
) -> Session:
    sid = session_id or x_session_id
    session = sessions.get(sid, create=create)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found or expired")
    return session


def get_recording_or_404(recording_id: str, session: Session):
    rec = session.recordings.get(recording_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Recording not found in this session")
    return rec


def error(status: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status, detail=detail)
