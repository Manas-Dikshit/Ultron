"""Non-destructive preprocessing verification on analytic signals."""

from __future__ import annotations

import numpy as np
import pytest


def test_bandpass_and_notch_attenuate_only_unwanted_components(client, csv_upload):
    sf = 256.0
    t = np.arange(0, 10, 1 / sf)
    # 10 Hz desired + 70 Hz out-of-band + 50 Hz line interference.
    desired = 10 * np.sin(2 * np.pi * 10 * t)
    hf = 10 * np.sin(2 * np.pi * 70 * t)
    line = 10 * np.sin(2 * np.pi * 50 * t)
    channels = {"C3": desired + hf + line, "C4": desired * 0.8 + hf * 0.8 + line * 0.8}
    headers, _, rid = csv_upload(sf=sf, duration=10.0, channels=channels)

    raw = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                     params={"processed": "false", "max_points": 3000}).json()["series"]["C3"]["values"]
    raw_amp = np.max(np.abs(raw))

    r = client.post(f"/api/v1/recordings/{rid}/preprocess", headers=headers, json={
        "steps": [
            {"step_type": "bandpass", "parameters": {"lowcut": 1, "highcut": 40, "order": 4}},
            {"step_type": "notch", "parameters": {"frequency": 50, "bandwidth": 2}},
        ],
        "preserve_original": True,
    })
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "preprocessed"
    assert out["applied_steps"] == ["bandpass", "notch"]

    proc = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                      params={"processed": "true", "max_points": 3000}).json()["series"]["C3"]["values"]
    proc_amp = np.max(np.abs(proc))
    assert proc_amp > 5.0, "10 Hz component should be preserved"
    assert proc_amp < raw_amp * 0.7, "70 Hz and 50 Hz components should be attenuated"

    # Raw signal remains untouched and reset restores processed view to raw.
    raw_after = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                           params={"processed": "false", "max_points": 3000}).json()["series"]["C3"]["values"]
    assert raw_after == raw
    rst = client.post(f"/api/v1/recordings/{rid}/preprocess/reset", headers=headers)
    assert rst.status_code == 200
    assert rst.json()["preprocessed"] is False
    restored = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                          params={"processed": "true", "max_points": 3000}).json()["series"]["C3"]["values"]
    assert restored == raw


def test_preprocessing_status_and_invalid_step(client, csv_upload):
    headers, _, rid = csv_upload(duration=4.0)
    st = client.get(f"/api/v1/recordings/{rid}/preprocess", headers=headers)
    assert st.status_code == 200
    assert st.json()["preprocessed"] is False

    bad = client.post(f"/api/v1/recordings/{rid}/preprocess", headers=headers,
                      json={"steps": [{"step_type": "nonexistent_step", "parameters": {}}]})
    assert bad.status_code == 400
