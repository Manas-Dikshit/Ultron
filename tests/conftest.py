"""Shared fixtures for Ultron verification tests.

All tests use real numerical signals, real temporary files and the real API.
No responses or computed values are mocked.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def csv_upload(client: TestClient):
    """Upload a deterministic multi-channel CSV and return (headers, session_id, recording_id)."""
    def _upload(sf: float = 256.0, duration: float = 8.0,
                channels: Dict[str, np.ndarray] | None = None,
                units: str = "uV") -> tuple[Dict[str, str], str, str]:
        t = np.arange(0, duration, 1 / sf)
        if channels is None:
            channels = {
                "Fp1": 12 * np.sin(2 * np.pi * 10 * t),
                "Fp2": 12 * np.sin(2 * np.pi * 10 * t + 0.3),
                "C3": 8 * np.sin(2 * np.pi * 10 * t + 0.6),
                "C4": 8 * np.sin(2 * np.pi * 10 * t + 0.9),
                "O1": 6 * np.sin(2 * np.pi * 8 * t + 0.2),
                "O2": 6 * np.sin(2 * np.pi * 8 * t + 0.5),
            }
        header = "time," + ",".join(channels.keys())
        lines = [header]
        for i, x in enumerate(t):
            lines.append(f"{x:.6f}," + ",".join(f"{v[i]:.6f}" for v in channels.values()))
        payload = "\n".join(lines).encode("utf-8")
        r = client.post(
            "/api/v1/recordings/",
            files={"files": ("test_recording.csv", payload, "text/csv")},
            data={"csv_config": (
                '{"sampling_rate": %s, "units": "%s", "time_column": "time", "has_header": true}'
                % (sf, units)
            )},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        sid = body["session_id"]
        rid = body["recording"]["recording_id"]
        return {"X-Session-Id": sid}, sid, rid

    return _upload


def wait_analysis(client: TestClient, headers: Dict[str, str], analysis_id: str,
                  timeout: float = 60.0) -> Dict[str, Any]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = client.get(f"/api/v1/analysis/{analysis_id}/status", headers=headers)
        assert st.status_code == 200, st.text
        j = st.json()
        if j["status"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.05)
    raise AssertionError(f"Analysis {analysis_id} did not finish within {timeout}s")


def run_analysis(client: TestClient, headers: Dict[str, str], recording_id: str,
                 analysis_type: str, parameters: Dict[str, Any] | None = None) -> Dict[str, Any]:
    r = client.post("/api/v1/analysis/", headers=headers, json={
        "recording_id": recording_id,
        "analysis_type": analysis_type,
        "parameters": parameters or {},
    })
    assert r.status_code == 200, r.text
    aid = r.json()["analysis_id"]
    return wait_analysis(client, headers, aid)
