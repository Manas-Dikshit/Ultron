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

    def amplitudes(processed: str):
        j = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                       params={"processed": processed, "max_points": 3000}).json()
        t = np.asarray(j["series"]["C3"]["times"])
        v = np.asarray(j["series"]["C3"]["values"])
        # Compare interior portion to avoid zero-phase IIR boundary transients.
        mask = (t >= 1.0) & (t <= 9.0)
        fft = np.abs(np.fft.rfft(v[mask]))
        freqs = np.fft.rfftfreq(int(mask.sum()), 1.0 / sf)
        return {hz: float(fft[np.argmin(np.abs(freqs - hz))]) for hz in (10, 50, 70)}, v

    raw_amp, raw = amplitudes("false")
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

    proc_amp, proc = amplitudes("true")
    assert proc_amp[10] > 0.9 * raw_amp[10], "10 Hz component should be preserved"
    assert proc_amp[50] < 0.05 * raw_amp[50], "50 Hz line interference should be attenuated"
    assert proc_amp[70] < 0.05 * raw_amp[70], "70 Hz out-of-band component should be attenuated"

    # Raw signal remains untouched and reset restores processed view to raw.
    raw_after = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                           params={"processed": "false", "max_points": 3000}).json()["series"]["C3"]["values"]
    np.testing.assert_allclose(raw_after, raw)
    rst = client.post(f"/api/v1/recordings/{rid}/preprocess/reset", headers=headers)
    assert rst.status_code == 200
    assert rst.json()["preprocessed"] is False
    restored = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                          params={"processed": "true", "max_points": 3000}).json()["series"]["C3"]["values"]
    np.testing.assert_allclose(restored, raw)


def test_preprocessing_status_and_invalid_step(client, csv_upload):
    headers, _, rid = csv_upload(duration=4.0)
    st = client.get(f"/api/v1/recordings/{rid}/preprocess", headers=headers)
    assert st.status_code == 200
    assert st.json()["preprocessed"] is False

    bad = client.post(f"/api/v1/recordings/{rid}/preprocess", headers=headers,
                      json={"steps": [{"step_type": "nonexistent_step", "parameters": {}}]})
    assert bad.status_code == 400


def test_ica_decomposition_api(client, csv_upload):
    sf = 256.0
    t = np.arange(0, 10, 1 / sf)
    s1 = 10 * np.sin(2 * np.pi * 10 * t)
    s2 = 7 * np.sin(2 * np.pi * 20 * t)
    channels = {
        "Fp1": s1 + 0.4 * s2,
        "C3": 0.6 * s1 - 0.8 * s2,
        "O1": 0.2 * s1 + s2,
    }
    headers, _, rid = csv_upload(sf=sf, duration=10.0, channels=channels)
    r = client.post(f"/api/v1/recordings/{rid}/preprocess/ica", headers=headers,
                    params={"n_components": 2})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["n_components"] == 2
    assert len(j["components"]) == 2
    for comp in j["components"]:
        assert len(comp["topography"]) == 3
        assert np.isfinite(comp["topography"]).all()
        assert np.isfinite(comp["timeseries"]).all()
        assert comp["variance"] > 0
