"""Helpers shared across Ultron API tests."""

from __future__ import annotations

import time
from typing import Any, Dict


def wait_analysis(client, headers: Dict[str, str], analysis_id: str,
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


def run_analysis(client, headers: Dict[str, str], recording_id: str,
                 analysis_type: str, parameters: Dict[str, Any] | None = None) -> Dict[str, Any]:
    r = client.post("/api/v1/analysis/", headers=headers, json={
        "recording_id": recording_id,
        "analysis_type": analysis_type,
        "parameters": parameters or {},
    })
    assert r.status_code == 200, r.text
    aid = r.json()["analysis_id"]
    return wait_analysis(client, headers, aid)
