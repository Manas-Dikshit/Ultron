"""Real file ingestion, unit normalization, validation, and windowed signal access."""

from __future__ import annotations

import json

import numpy as np
import pyedflib
import pytest

from backend.app.ingestion.readers import unit_to_uv


def test_unit_conversion():
    assert unit_to_uv("uV") == pytest.approx(1.0)
    assert unit_to_uv("µV") == pytest.approx(1.0)
    assert unit_to_uv("mV") == pytest.approx(1e3)
    assert unit_to_uv("V") == pytest.approx(1e6)
    assert unit_to_uv("nV") == pytest.approx(1e-3)


def test_csv_upload_metadata_and_signal_window(client, csv_upload):
    headers, sid, rid = csv_upload(sf=256.0, duration=8.0)
    m = client.get(f"/api/v1/recordings/{rid}/metadata", headers=headers)
    assert m.status_code == 200
    md = m.json()
    assert md["sampling_frequency"] == pytest.approx(256.0)
    assert md["n_channels"] == 6
    assert md["n_samples"] == 2048
    assert md["recording_duration"] == pytest.approx(8.0)
    assert [c["name"] for c in md["channels"]] == ["Fp1", "Fp2", "C3", "C4", "O1", "O2"]
    assert md["units"] == "µV"
    assert md["quality_score"] is not None

    sig = client.get(f"/api/v1/recordings/{rid}/signal", headers=headers,
                     params={"start": 1.0, "duration": 2.0, "max_points": 512})
    assert sig.status_code == 200
    s = sig.json()
    assert "Fp1" in s["series"]
    assert len(s["series"]["Fp1"]["times"]) <= 512
    assert all(0.99 <= t <= 3.01 for t in s["series"]["Fp1"]["times"])
    # The 10 Hz sine amplitude must be preserved by peak-preserving display downsampling.
    vals = np.asarray(s["series"]["Fp1"]["values"])
    assert 10.0 <= np.max(np.abs(vals)) <= 12.5


def test_csv_inspect_and_millivolt_scaling(client):
    t = np.arange(0, 4, 1 / 256)
    # 0.01 mV = 10 uV
    payload = ("time,C3,C4\n" + "\n".join(
        f"{x:.5f},{0.01 * np.sin(2 * np.pi * 10 * x):.6f},{0.01 * np.sin(2 * np.pi * 10 * x + 0.5):.6f}"
        for x in t)).encode()
    insp = client.post("/api/v1/recordings/inspect-csv",
                       files={"file": ("millivolts.csv", payload, "text/csv")})
    assert insp.status_code == 200, insp.text
    assert insp.json()["inferred_time_column"] == "time"
    assert insp.json()["suggested_channel_columns"] == ["C3", "C4"]

    up = client.post("/api/v1/recordings/",
                     files={"files": ("millivolts.csv", payload, "text/csv")},
                     data={"csv_config": json.dumps({
                         "sampling_rate": 256, "units": "mV", "time_column": "time", "has_header": True
                     })})
    assert up.status_code == 200, up.text
    sid = up.json()["session_id"]
    rid = up.json()["recording"]["recording_id"]
    h = {"X-Session-Id": sid}
    sig = client.get(f"/api/v1/recordings/{rid}/signal", headers=h, params={"max_points": 2000}).json()
    assert np.max(np.abs(sig["series"]["C3"]["values"])) == pytest.approx(10.0, abs=1.0)


def test_real_edf_plus_ingestion_and_annotations(client, tmp_path):
    path = tmp_path / "real_edfplus.edf"
    sf = 256
    n_sec = 6
    writer = pyedflib.EdfWriter(str(path), 3, file_type=pyedflib.FILETYPE_EDFPLUS)
    headers = [{
        "label": name, "dimension": "uV", "sample_frequency": sf,
        "physical_min": -100, "physical_max": 100,
        "digital_min": -32768, "digital_max": 32767,
    } for name in ("Fp1", "C3", "O1")]
    writer.setSignalHeaders(headers)
    writer.set_number_of_annotation_signals(1)
    for sec in range(n_sec):
        t = np.arange(sec, sec + 1, 1 / sf)
        writer.writePhysicalSamples(15 * np.sin(2 * np.pi * 10 * t))
        writer.writePhysicalSamples(12 * np.sin(2 * np.pi * 10 * t + 0.4))
        writer.writePhysicalSamples(9 * np.sin(2 * np.pi * 8 * t))
    writer.writeAnnotation(1.0, 0.2, "stim_A")
    writer.writeAnnotation(3.0, 0.2, "stim_B")
    writer.close()

    r = client.post("/api/v1/recordings/", files={"files": (path.name, path.read_bytes(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    body = r.json()
    h = {"X-Session-Id": body["session_id"]}
    rid = body["recording"]["recording_id"]
    md = body["recording"]
    assert md["file_format"].upper().startswith("EDF")
    assert md["sampling_frequency"] == pytest.approx(sf)
    assert md["n_samples"] == sf * n_sec
    assert [c["name"] for c in md["channels"]] == ["Fp1", "C3", "O1"]
    assert md["event_count"] >= 2

    ev = client.get(f"/api/v1/recordings/{rid}/events", headers=h)
    assert ev.status_code == 200
    assert len(ev.json().get("events", [])) >= 2


def test_invalid_files_rejected(client, tmp_path):
    bad = tmp_path / "not_eeg.txt"
    bad.write_text("hello")
    r = client.post("/api/v1/recordings/", files={"files": (bad.name, bad.read_bytes(), "text/plain")})
    assert r.status_code == 400

    # A channel containing only non-numeric garbage is rejected, not silently flatlined.
    corrupt_csv = ("time,C3\n" + "\n".join(f"{i/256:.5f},abc" for i in range(600))).encode()
    r2 = client.post("/api/v1/recordings/", files={"files": ("bad.csv", corrupt_csv, "text/csv")},
                     data={"csv_config": json.dumps({"sampling_rate": 256, "units": "uV", "has_header": True})})
    assert r2.status_code == 400

    # Partial non-numeric/missing cells are imputed with 0 and explicitly disclosed.
    partial = ("time,C3\n" + "\n".join(
        f"{i/256:.5f}," + ("abc" if i % 50 == 0 else f"{(5*np.sin(2*np.pi*10*i/256)):.4f}")
        for i in range(600))).encode()
    r_partial = client.post("/api/v1/recordings/", files={"files": ("partial.csv", partial, "text/csv")},
                            data={"csv_config": json.dumps({"sampling_rate": 256, "units": "uV", "has_header": True})})
    assert r_partial.status_code == 200
    assert any("non-numeric" in w for w in r_partial.json()["recording"]["warnings"])

    # No sampling rate and no time column -> must refuse to guess.
    no_sf = ("C3,C4\n" + "\n".join("1.0,2.0" for _ in range(600))).encode()
    r3 = client.post("/api/v1/recordings/", files={"files": ("nosf.csv", no_sf, "text/csv")},
                     data={"csv_config": json.dumps({"units": "uV", "has_header": True})})
    assert r3.status_code == 400


def test_session_isolation_and_deletion(client, csv_upload):
    h1, _, rid1 = csv_upload(duration=2.0)
    h2, _, rid2 = csv_upload(duration=2.0)
    assert h1["X-Session-Id"] != h2["X-Session-Id"]
    assert client.get(f"/api/v1/recordings/{rid1}/metadata", headers=h2).status_code == 404
    assert client.delete(f"/api/v1/recordings/{rid1}", headers=h1).status_code == 200
    assert client.get(f"/api/v1/recordings/{rid1}/metadata", headers=h1).status_code == 404
